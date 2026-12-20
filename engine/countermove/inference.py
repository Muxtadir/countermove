"""Shared web and CLI pipeline. The model proposes facts, never a counteroffer.

Resolve terms only from the messages available at this point in the replay.
Reject unsupported values and stale updates before considering a draft. Keep
binding records separate from the extraction, including its supersession links.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Literal

from .draft import blocked_draft, build_draft, follow_up
from .models import (
    BlockerKind,
    Commitment,
    Diagnosis,
    Draft,
    DraftStatus,
    Evidence,
    Extraction,
    FeasibilityResult,
    Message,
    Party,
    Term,
    TermKind,
    TermState,
    Thread,
    Visibility,
)
from .quotes import quote_appears, starts_at_launch, supports_booking, supports_term
from .solver import MAX_TERM_DAYS, applicable_commitments, solve

Backend = Literal["fixture", "live", "rules", "codex_cli", "groq_cache", "groq_recording"]


@dataclass
class AnalysisResult:
    input_version: str
    extraction: Extraction
    feasibility: FeasibilityResult
    draft: Draft
    rejected_quotes: list[Evidence]
    backend: Backend
    is_live: bool


def compute_input_version(
    thread: Thread,
    commitments: list[Commitment],
    selected_days: int | None = None,
    extraction: Extraction | None = None,
) -> str:
    """Include identity, visibility, evidence and the exact offer under review."""
    payload = {
        "deal": thread.deal_id,
        "creator": thread.creator,
        "messages": [m.model_dump(mode="json") for m in thread.chronological()],
        "commitments": sorted(c.model_dump_json() for c in commitments),
        "selected_days": selected_days,
        "extraction": extraction.model_dump(mode="json") if extraction else None,
    }
    blob = json.dumps(payload, sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()[:24]


def _apply_supersessions(
    terms: list[Term],
    links: list[tuple[str, str]],
    order: dict[str, int],
    errors: list[str],
) -> tuple[list[Term], list[tuple[str, str]]]:
    """A duration update must not supersede the fee in the same message."""
    kinds: dict[str, set[TermKind]] = {}
    for term in terms:
        for e in term.evidence:
            kinds.setdefault(e.message_id, set()).add(term.kind)
    updates = []
    for old, new in links:
        if (
            old not in order
            or new not in order
            or order[old] >= order[new]
            or not (kinds.get(old, set()) & kinds.get(new, set()))
        ):
            errors.append("unverified term update")
            continue
        updates.append((old, new))

    result = []
    for term in terms:
        sources = {e.message_id for e in term.evidence}
        replacements = [
            new
            for old, new in updates
            if old in sources and new not in sources and term.kind in kinds[new]
        ]
        if term.superseded_by and term.superseded_by not in replacements:
            errors.append("unverified replacement")
        if term.state == TermState.SUPERSEDED and not replacements:
            errors.append("missing replacement")
            continue
        if replacements and term.state not in (TermState.CONFIRMED, TermState.REJECTED):
            term = term.model_copy(
                update={
                    "state": TermState.SUPERSEDED,
                    "superseded_by": max(replacements, key=order.get),
                }
            )
        result.append(term)
    return result, updates


def _validate_extraction(
    extraction: Extraction, thread: Thread, errors: list[str]
) -> tuple[Extraction, list[Evidence]]:
    """A matching quote alone cannot justify a value absent from the quote."""
    messages = {m.id: m for m in thread.chronological() if m.deal_id == thread.deal_id}
    order = {mid: i for i, mid in enumerate(messages)}
    rejected: list[Evidence] = []

    def clean(evidence: list[Evidence]) -> list[Evidence]:
        valid = []
        for e in evidence:
            source = messages.get(e.message_id)
            if source and quote_appears(e.quote, source.text):
                valid.append(e)
            else:
                rejected.append(e)
                errors.append("unverified quote")
        return valid

    terms = []
    for term in extraction.terms:
        term = term.model_copy(update={"evidence": clean(term.evidence)})
        if supports_term(term, messages):
            terms.append(term)
        else:
            errors.append(term.kind.value)
    terms, links = _apply_supersessions(terms, extraction.supersessions, order, errors)
    evidence = clean(extraction.diagnosis.evidence)
    if not evidence:
        errors.append("diagnosis evidence")
    return extraction.model_copy(
        update={
            "terms": terms,
            "supersessions": links,
            "diagnosis": extraction.diagnosis.model_copy(update={"evidence": evidence}),
        }
    ), rejected


def _current(terms: list[Term], messages: list[Message], errors: list[str]) -> dict[TermKind, Term]:
    """Confirmed terms take precedence. Undecided alternatives require review."""
    active = {}
    for kind in TermKind:
        candidates = [
            t
            for t in terms
            if t.kind == kind and t.state not in (TermState.REJECTED, TermState.SUPERSEDED)
        ]
        fixed = [t for t in candidates if t.state == TermState.CONFIRMED]
        options = fixed or candidates
        if len({(t.value, t.min_value, t.max_value) for t in options}) != 1:
            errors.append(kind.value)
            continue
        active[kind] = options[0]

    excl = active.get(TermKind.EXCLUSIVITY_DAYS)
    if excl:
        by_id = {m.id: m for m in messages}
        if not starts_at_launch(list(active.values()), by_id):
            errors.append("exclusivity start date")
        # A model may overlook a later legal update. Don't let a previous
        # flexible term survive a newer, uncited duration or exclusivity change.
        cited = {
            e.message_id
            for e in excl.evidence
            if by_id[e.message_id].visibility == Visibility.EXTERNAL
        }
        for m in reversed(messages):
            if m.id in cited:
                if excl.state == TermState.FLEXIBLE and re.search(
                    r"\b(?:mandatory|no exceptions|non[- ]?negotiable)\b", m.text, re.I
                ):
                    errors.append("contradictory exclusivity terms")
                break
            if m.visibility == Visibility.EXTERNAL and re.search(
                r"\b(?:exclusiv\w*|mandatory|\d+[ -](?:calendar )?days?)\b", m.text, re.I
            ):
                errors.append("later exclusivity update")
                break
    return active


_OFFER_BLOCKERS = {
    BlockerKind.NO_CONFLICT,
    BlockerKind.EXCLUSIVITY_CONFLICT,
    BlockerKind.TERMS_CANNOT_COEXIST,
}


def _diagnose(diagnosis: Diagnosis, result: FeasibilityResult, category: str) -> Diagnosis:
    """Recompute the explanation from the actual scenario, even in replay."""
    requested = result.requested_days
    if not result.best:
        blocker = BlockerKind.TERMS_CANNOT_COEXIST
        if result.min_days == requested:
            summary = (
                f"The {requested}-day request conflicts with the signed {category} booking. "
                "No shorter term is authorized. Reopen the terms or decline."
            )
        else:
            summary = (
                f"Even the {result.min_days}-day minimum conflicts with the signed {category} booking. "
                "Reopen the terms or decline."
            )
    elif result.best.exclusivity_days < requested:
        blocker = BlockerKind.EXCLUSIVITY_CONFLICT
        summary = (
            f"The requested {requested} days overlap a signed {category} booking. "
            f"Offer up to {result.best.exclusivity_days} days without changing the fee or launch."
        )
    else:
        blocker = BlockerKind.NO_CONFLICT
        summary = (
            f"The full {requested} days fit the bookings on file. "
            "Review the original terms with the creator before confirming."
        )
    return diagnosis.model_copy(
        update={"blocker": blocker, "summary": summary, "owed_by": Party.MANAGER}
    )


def _prepare_offer(
    thread: Thread,
    commitments: list[Commitment],
    cleaned: Extraction,
    errors: list[str],
    selected_days: int | None,
    version: str,
) -> tuple[FeasibilityResult, Draft, Diagnosis] | None:
    messages = thread.chronological()
    errors.extend(cleaned.diagnosis.unknowns)
    active = _current(
        cleaned.terms,
        [m for m in messages if m.deal_id == thread.deal_id],
        errors,
    )
    if errors:
        return None

    category = active[TermKind.CATEGORY].value
    fee = int(active[TermKind.FEE].value)
    launch = date.fromisoformat(active[TermKind.LAUNCH_DATE].value)
    term = active[TermKind.EXCLUSIVITY_DAYS]
    requested = int(term.value)
    minimum = term.min_value if term.min_value is not None else requested
    if requested > min(MAX_TERM_DAYS, (date.max - launch).days) or (
        minimum == 0 and launch == date.min
    ):
        errors.append("exclusivity date range")
        return None
    bookings = applicable_commitments(commitments, category, thread.creator)
    records = {m.id: m for m in messages}
    for booking in bookings:
        if booking.deal_id == thread.deal_id or not supports_booking(booking, records):
            errors.append("signed booking evidence")
            return None

    result = solve(
        launch=launch,
        fee=fee,
        requested_days=requested,
        min_days=minimum,
        category=category,
        commitments=bookings,
        selected_days=selected_days,
    )
    draft = build_draft(
        feasibility=result,
        fee=fee,
        launch=launch,
        deliverable=active[TermKind.DELIVERABLE].value,
        category=category,
        input_version=version,
    )
    return result, draft, _diagnose(cleaned.diagnosis, result, category)


def analyze_thread(
    thread: Thread,
    commitments: list[Commitment],
    *,
    extraction: Extraction,
    backend: Backend = "fixture",
    is_live: bool = False,
    review_date: date | None = None,
    selected_days: int | None = None,
) -> AnalysisResult:
    """Inspect one historical snapshot. Only a feasible selection can be drafted."""
    if extraction.deal_id != thread.deal_id:
        raise ValueError("extraction does not belong to this deal")
    version = compute_input_version(
        thread,
        commitments,
        selected_days,
        extraction
        if is_live or backend in ("rules", "codex_cli", "groq_cache", "groq_recording")
        else None,
    )
    if review_date:
        version = hashlib.sha256((version + review_date.isoformat()).encode()).hexdigest()[:24]
    errors: list[str] = []
    cleaned, rejected = _validate_extraction(extraction, thread, errors)
    diagnosis = cleaned.diagnosis
    proposal = None
    if diagnosis.blocker in _OFFER_BLOCKERS:
        proposal = _prepare_offer(thread, commitments, cleaned, errors, selected_days, version)
    if proposal:
        feasibility, draft, diagnosis = proposal
    else:
        if selected_days is not None:
            raise ValueError("no offer available to adjust")
        if errors:
            diagnosis = Diagnosis(
                blocker=BlockerKind.NEEDS_CLARIFICATION,
                owed_by=Party.MANAGER,
                summary="The available evidence is incomplete. Verify the open items before proposing terms.",
                evidence=diagnosis.evidence,
                unknowns=list(dict.fromkeys(diagnosis.unknowns + errors)),
            )
            draft = blocked_draft(version, "needs_clarification", diagnosis.summary)
        else:
            draft = follow_up(diagnosis, version)
        feasibility = FeasibilityResult(
            requested_days=0,
            min_days=0,
            feasible_days=[],
            suppress_draft=draft.status != DraftStatus.READY_FOR_REVIEW,
        )

    return AnalysisResult(
        input_version=version,
        extraction=cleaned.model_copy(update={"diagnosis": diagnosis}),
        feasibility=feasibility,
        draft=draft,
        rejected_quotes=rejected,
        backend=backend,
        is_live=is_live,
    )
