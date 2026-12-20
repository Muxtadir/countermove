"""Verbatim quote validation.

Every material fact the engine keeps must be backed by a quote that appears
*verbatim* in its source message. This module is the single gate. If a quote
does not appear in the referenced message, it is rejected — the fact is dropped
and surfaced as unknown rather than trusted.

We normalise only whitespace (collapse runs of spaces/newlines to one space and
trim ends). We do NOT lowercase, strip punctuation, or do fuzzy matching: a
"same meaning, different words" rewrite must FAIL to match, which is the correct
behaviour — the caller then marks the fact unknown gracefully.
"""

from __future__ import annotations

import re
from datetime import date

from .models import Commitment, Evidence, Message, Term, TermKind, TermState, Thread, Visibility

_WS = re.compile(r"\s+")


def _norm(text: str) -> str:
    """Collapse whitespace; preserve case and punctuation."""
    return _WS.sub(" ", text).strip()


def quote_appears(quote: str, source_text: str) -> bool:
    """True iff ``quote`` appears verbatim (whitespace-normalised) in source."""
    if not quote.strip():
        return False
    return _norm(quote) in _norm(source_text)


def validate_evidence(ev: Evidence, thread: Thread) -> bool:
    """True iff ``ev.quote`` appears verbatim in message ``ev.message_id``."""
    by_id = {m.id: m for m in thread.messages}
    msg: Message | None = by_id.get(ev.message_id)
    if msg is None:
        return False
    return quote_appears(ev.quote, msg.text)


def filter_valid_evidence(
    evidence: list[Evidence], thread: Thread
) -> tuple[list[Evidence], list[Evidence]]:
    """Split evidence into (valid, rejected) against the thread."""
    valid: list[Evidence] = []
    rejected: list[Evidence] = []
    for ev in evidence:
        (valid if validate_evidence(ev, thread) else rejected).append(ev)
    return valid, rejected


def _date_pattern(day: date) -> str:
    """Accept explicit ISO dates or named months with a year. No 1/2 ambiguity."""
    month = f"(?:{day:%B}|{day:%b}\\.?)"
    return (
        rf"(?<!\w)(?:{day.isoformat()}|{month} 0?{day.day}(?:st|nd|rd|th)?,? {day.year}"
        rf"|0?{day.day} {month} {day.year})(?!\w)"
    )


def _days_pattern(days: int) -> str:
    return rf"(?<![\d.]){days}(?:(?:-|–| to )\d+)?[ -](?:calendar[ -])?days?\b"


def _label_pattern(value: str) -> str:
    return rf"(?<!\w){re.escape(_norm(value))}(?!\w)"


def _category_is_scoped(
    category: str, evidence: list[Evidence], messages: dict[str, Message]
) -> bool:
    """A different noun elsewhere in the message must not evade a booking."""
    label = _label_pattern(category)
    scoped = re.compile(
        rf"(?:{label}(?: category)? exclusiv\w*|"
        rf"exclusiv\w* (?:for|in|on|to|within) (?:the )?{label})",
        re.I,
    )
    return any(
        re.search(label, _norm(e.quote), re.I) and scoped.search(_norm(messages[e.message_id].text))
        for e in evidence
    )


def _cited(pattern: str, evidence: list[Evidence], messages: dict[str, Message]) -> bool:
    # Match both to prevent clipping source values ("$1" out of "$12,000").
    rule = re.compile(pattern, re.I)
    return any(
        rule.search(_norm(e.quote)) and rule.search(_norm(messages[e.message_id].text))
        for e in evidence
    )


def supports_booking(booking: Commitment, messages: dict[str, Message]) -> bool:
    """Check the binding facts against a record from that specific deal."""
    if not booking.evidence:
        return False
    for e in booking.evidence:
        msg = messages.get(e.message_id)
        if msg is None or msg.deal_id != booking.deal_id or not quote_appears(e.quote, msg.text):
            return False
    required = [
        _label_pattern(booking.brand),
        _label_pattern(booking.category),
        _date_pattern(booking.launch),
    ]
    if booking.exclusivity_days:
        required.append(_days_pattern(booking.exclusivity_days))
    return all(_cited(rule, booking.evidence, messages) for rule in required)


def supports_term(term: Term, messages: dict[str, Message]) -> bool:
    """Check values inside already-verified focal, brand-visible citations.

    A private note may corroborate agreement but cannot authorize an amount,
    date or other term on its own. Ambiguous formats go back to review.
    """
    public = [e for e in term.evidence if messages[e.message_id].visibility == Visibility.EXTERNAL]
    value = term.value
    if not public or not value or not value.strip():
        return False
    if term.kind == TermKind.CATEGORY:
        return _category_is_scoped(value, public, messages)
    if term.kind == TermKind.DELIVERABLE:
        return _cited(_label_pattern(value), public, messages)
    if term.kind == TermKind.LAUNCH_DATE:
        try:
            day = date.fromisoformat(value)
        except ValueError:
            return False
        return _cited(_date_pattern(day), public, messages)
    if not re.fullmatch(r"[0-9]{1,15}", value):
        return False
    number = int(value)
    if term.kind == TermKind.FEE:
        amount = rf"(?:{number:,}|{number})(?:\.00)?(?![\w]|[.,]\d)"
        return _cited(
            rf"(?:(?:\$|\bUSD ) *{amount}|(?<![\d.,]){amount} (?:USD|dollars)\b)",
            public,
            messages,
        )

    minimum = term.min_value if term.min_value is not None else number
    maximum = term.max_value if term.max_value is not None else number
    if not 0 <= minimum <= maximum == number:
        return False
    if minimum != maximum and term.state not in (TermState.FLEXIBLE, TermState.SUPERSEDED):
        return False
    if term.state == TermState.FLEXIBLE and term.min_value is None:
        return False
    if not _cited(_days_pattern(minimum), public, messages):
        return False
    if minimum < maximum:
        # A payment deadline elsewhere in a message is not a lower bound.
        floor = re.compile(
            rf"(?:at least|minimum(?: of)?|as (?:little|few) as|down to|"
            rf"no (?:less|fewer) than|consider|accept|flexible (?:from|to)) {_days_pattern(minimum)}"
            rf"|\b{minimum}[ -](?:calendar )?days? minimum\b"
            rf"|\b{minimum}(?:-|–| to | and ){_days_pattern(maximum)}",
            re.I,
        )
        if not any(floor.search(_norm(messages[e.message_id].text)) for e in public):
            return False
    # Historical evidence may cite the obsolete minimum alone. It has no
    # authority over the current offer and is only displayed during replay.
    if term.state == TermState.SUPERSEDED:
        return any(
            re.search(_days_pattern(maximum), _norm(messages[e.message_id].text), re.I)
            for e in public
        )
    return _cited(_days_pattern(maximum), public, messages)


_START = re.compile(
    r"\b(?:start(?:s|ing)?|begin(?:s|ning)?|from|effective|on) "
    r"(?:(?:on|from) )?(?:the )?(?:launch|post(?:ing)? (?:day|date)|day (?:it posts|of (?:launch|posting)))\b",
    re.I,
)


def starts_at_launch(terms: list[Term], messages: dict[str, Message]) -> bool:
    """Our interval convention requires evidence of a launch-day start."""
    return any(
        _START.search(_norm(messages[e.message_id].text))
        for term in terms
        for e in term.evidence
        if messages[e.message_id].visibility == Visibility.EXTERNAL
    )
