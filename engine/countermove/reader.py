"""Small, explicit offline grammar for new synthetic conversations.

Match whole statements. Never splice a new fee into an old offer or treat
unrecognized context as permission. All quotes preserve the original text.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from .models import (
    BlockerKind,
    Diagnosis,
    Evidence,
    Extraction,
    Message,
    Party,
    Term,
    TermKind,
    TermState,
    Thread,
    Visibility,
)
from .solver import MAX_TERM_DAYS

_FLAGS = re.ASCII | re.IGNORECASE
_MINIMUM = (
    r"(?P<floor>We can (?:accept|consider) (?:any term of )?at least "
    r"(?P<minimum>[1-9][0-9]{0,4}) (?:calendar )?days?\.?)"
)
_OFFER = re.compile(
    r"(?P<price>We (?:can (?:do|pay|offer)|will pay|offer) "
    r"\$(?P<fee>[1-9][0-9]{0,2}(?:,[0-9]{3}){1,4}|[1-9][0-9]{0,14}) "
    r"for (?P<scope>(?:one|1|a) (?:Instagram Reel|Reel|Story|video|post|TikTok)) "
    r"on (?P<launch>[0-9]{4}-[0-9]{2}-[0-9]{2}|[A-Za-z]{3,9}\.? [0-9]{1,2},? [0-9]{4})\.)\s+"
    r"(?P<restriction>We (?:need|require|prefer|request) (?P<days>[1-9][0-9]{0,4}) "
    r"(?:calendar )?days? of (?P<category>[a-z]{2,32}) exclusivity,? "
    r"(?:starting (?:on )?|from )(?:the )?(?:launch(?: day| date)?|day it posts|posting date)\.?)"
    rf"(?:\s+{_MINIMUM})?",
    _FLAGS,
)

# Resolve only explicit current status reports from the brand. The manager
# may also ask for a brief or a budget. Other questions require a human reply.
_PENDING = r"(?:we(?:'re| are) (?:still )?(?:waiting for|awaiting)|we (?:still )?need)"
_BRAND_STATUS = {
    BlockerKind.MISSING_APPROVAL: (
        rf"{_PENDING} (?:the )?(?:legal |internal |final )?(?:approval|sign-off)"
        r"|(?:legal |final |internal )?(?:approval|sign-off) is (?:still )?pending"
        r"|legal (?:hasn't|has not) (?:approved|signed off)(?: yet)?"
    ),
    BlockerKind.MISSING_BRIEF: (
        r"(?:the |our )?(?:campaign )?brief (?:isn't|is not|is still not) ready(?: yet)?"
        r"|we(?:'re| are) (?:still )?(?:preparing|working on|putting together) the (?:campaign )?brief"
        r"|we (?:don't|do not) have (?:a |the )?(?:campaign )?brief(?: yet)?"
        r"|(?:(?:the |our )?(?:campaign )?brief is (?:still )?with (?:the |our )?"
        r"(?:creative|marketing|production) team\. )?"
        r"we (?:don't|do not) have (?:a |the )?(?:final |confirmed )?"
        r"(?:scope|brief|deliverables) (?:to share|to send)(?: yet)?"
    ),
    BlockerKind.UNCERTAIN_BUDGET: (
        r"(?:the |our )?budget (?:is (?:still )?(?:unclear|pending|unconfirmed|undecided|open)"
        r"|(?:is not|isn't|hasn't been|has not been) (?:confirmed|set|approved|finali[sz]ed)(?: yet)?)"
        r"|we (?:haven't|have not) (?:confirmed|set|finali[sz]ed) (?:the |our )?budget(?: yet)?"
        rf"|{_PENDING} (?:the )?budget(?: approval| confirmation)?"
    ),
}
_REQUEST = r"(?:could|can|would) you (?:please )?(?:send|share|confirm|provide)"
_MANAGER_REQUESTS = {
    BlockerKind.MISSING_BRIEF: rf"{_REQUEST} (?:the |a )?(?:campaign )?brief\?",
    BlockerKind.UNCERTAIN_BUDGET: rf"{_REQUEST} (?:the |your )?budget(?: range)?\?",
}
_STATUS_TEXT = {
    BlockerKind.MISSING_APPROVAL: "The brand is waiting for approval before proceeding.",
    BlockerKind.MISSING_BRIEF: "The campaign brief is still outstanding. Ask for it before quoting.",
    BlockerKind.UNCERTAIN_BUDGET: "The brand still needs to confirm the campaign budget.",
}
_QUESTION = re.compile(
    r"(?:can|could|would|will|what|when|where|which|who|how|why|do|does|is|are|have) [^?!]+\?",
    _FLAGS,
)


def _launch(raw: str) -> date | None:
    value = raw.replace(",", "").replace(".", "")
    for fmt in ("%Y-%m-%d", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def _quote(message: Message, text: str | None = None) -> Evidence:
    return Evidence(message_id=message.id, quote=text or message.text.strip())


def _terms(messages: list[Message]) -> list[Term]:
    # The only supported continuation is an explicit lower bound by the
    # same brand. Revisions, alternative offers and mixed authors need review.
    if len(messages) > 2 or messages[0].speaker.strip().casefold() == "manager":
        return []
    first, last = messages[0], messages[-1]
    match = _OFFER.fullmatch(first.text.strip())
    if not match or match["category"].casefold() in {
        "no",
        "not",
        "non",
        "zero",
        "any",
        "all",
        "none",
    }:
        return []
    floor = match if match["minimum"] else None
    if len(messages) == 2:
        if first.speaker != last.speaker or floor:
            return []
        # A restated preference must match the original upper bound.
        preference = rf"We prefer (?:the full )?{match['days']} days but can consider (?:any term of )?at least (?P<minimum>[1-9][0-9]{{0,4}}) days\.(?: Same fee and launch date\.)?"
        floor = re.fullmatch(_MINIMUM, last.text.strip(), _FLAGS) or re.fullmatch(
            "(?P<floor>" + preference + ")", last.text.strip(), _FLAGS
        )
        if not floor:
            return []

    launch = _launch(match["launch"])
    days = int(match["days"])
    minimum = int(floor["minimum"]) if floor else days
    if not launch or not minimum <= days <= min(MAX_TERM_DAYS, (date.max - launch).days):
        return []

    price = _quote(first, match["price"])
    restriction = _quote(first, match["restriction"])
    evidence = [restriction]
    if floor:
        evidence.append(_quote(last, floor["floor"]))

    return [
        Term(
            kind=TermKind.FEE,
            state=TermState.PROPOSED,
            value=match["fee"].replace(",", ""),
            evidence=[price],
        ),
        Term(
            kind=TermKind.DELIVERABLE,
            state=TermState.PROPOSED,
            value=match["scope"],
            evidence=[price],
        ),
        Term(
            kind=TermKind.LAUNCH_DATE,
            state=TermState.PROPOSED,
            value=launch.isoformat(),
            evidence=[price],
        ),
        Term(
            kind=TermKind.CATEGORY,
            state=TermState.PROPOSED,
            value=match["category"],
            evidence=[restriction],
        ),
        Term(
            kind=TermKind.EXCLUSIVITY_DAYS,
            state=TermState.FLEXIBLE if minimum < days else TermState.PROPOSED,
            value=str(days),
            min_value=minimum,
            max_value=days,
            evidence=evidence,
        ),
    ]


def extract_local(thread: Thread) -> Extraction:
    """Read the current focal conversation without model calls or saved cases."""
    messages = [
        m
        for m in thread.chronological()
        if m.deal_id == thread.deal_id and m.visibility == Visibility.EXTERNAL
    ]
    if not messages or any(not m.text.strip() for m in messages):
        raise ValueError("A nonempty external conversation is required.")

    terms = _terms(messages)
    if terms:
        return Extraction(
            deal_id=thread.deal_id,
            terms=terms,
            diagnosis=Diagnosis(
                blocker=BlockerKind.NO_CONFLICT,
                owed_by=Party.MANAGER,
                summary="Check the proposed exclusivity against signed bookings.",
                evidence=terms[-1].evidence,
            ),
        )

    last = messages[-1]
    text = " ".join(last.text.split()).replace("’", "'")
    manager = last.speaker.strip().casefold() == "manager"
    rules = _MANAGER_REQUESTS if manager else _BRAND_STATUS
    for blocker, pattern in rules.items():
        if re.fullmatch(rf"(?:{pattern})\.?", text, _FLAGS):
            return Extraction(
                deal_id=thread.deal_id,
                diagnosis=Diagnosis(
                    blocker=blocker,
                    owed_by=Party.BRAND,
                    summary=_STATUS_TEXT[blocker],
                    evidence=[_quote(last)],
                ),
            )
    if _QUESTION.fullmatch(text):
        return Extraction(
            deal_id=thread.deal_id,
            diagnosis=Diagnosis(
                blocker=BlockerKind.UNANSWERED_QUESTION,
                owed_by=Party.BRAND if manager else Party.MANAGER,
                summary="The latest question has no recorded reply. Confirm the answer before responding.",
                evidence=[_quote(last)],
            ),
        )

    return Extraction(
        deal_id=thread.deal_id,
        diagnosis=Diagnosis(
            blocker=BlockerKind.NEEDS_CLARIFICATION,
            owed_by=Party.MANAGER,
            summary="The local rules could not establish a single current offer or next action.",
            unknowns=["Current terms or next action"],
            evidence=[_quote(last)],
        ),
    )
