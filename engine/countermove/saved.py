"""Read-only contract for manually generated, synthetic Codex reviews.

No subprocess code here. The API can revalidate an existing reading, never run it.
"""

import hashlib
import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from . import fixtures
from .inference import analyze_thread, compute_input_version
from .models import BlockerKind as K
from .models import Diagnosis, Evidence, Extraction, Party, Term, TermKind, TermState, Visibility
from .reader import extract_local
from .timing import promised_reply

SCENARIOS = {
    "maya": (fixtures.DEAL_ID, 3),
    "legal": (fixtures.DEAL_ID, 4),
    **{key.split("-")[0]: (key, len(case.messages)) for key, case in fixtures.CASES.items()},
}
ROOT = Path(__file__).resolve().parents[2]
VERSION = "codex-review-v1"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Offer(Strict):
    fee_usd: int
    deliverable: str
    launch: date
    category: str
    requested_days: int
    minimum_days: int
    requirement: Literal["mandatory", "negotiable"]


class Reading(Strict):
    brand: str
    creator: str
    offer: Offer | None
    promised_reply_by: date | None
    superseded_message_id: str | None
    blocker: Literal[
        "exclusivity_review",
        "missing_brief",
        "uncertain_budget",
        "missing_approval",
        "unanswered_question",
        "awaiting_promised_reply",
        "needs_clarification",
    ]
    owed_by: Party
    evidence: list[Evidence]
    missing: list[
        Literal[
            "brief",
            "scope",
            "usage rights",
            "budget",
            "approval",
            "answer",
            "deadline",
            "contract terms",
        ]
    ]
    risks: list[
        Literal[
            "calendar overlap",
            "unclear terms",
            "usage rights",
            "approval pending",
            "premature follow-up",
            "missing scope",
            "unconfirmed budget",
        ]
    ]
    strategies: list[
        Literal["shorten", "reopen", "clarify", "approval", "wait", "decline", "rights", "brief"]
    ]
    # Select from controlled language. The model never supplies the offer or addresses.
    opening: Literal[
        "Thanks for sharing the proposal.",
        "Thanks for outlining the campaign.",
        "Thanks for the update.",
    ]


class Saved(Strict):
    version: Literal["codex-review-v1"]
    key: str
    model: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$")
    finished: AwareDatetime
    elapsed_ms: int = Field(ge=1)
    reading: Reading


def directory():
    return Path(os.getenv("COUNTERMOVE_CACHE", ROOT / ".countermove"))


def configured_model():
    return os.getenv("CODEX_MODEL", "auto").strip() or "auto"


def key_for(thread, bookings):
    data = [VERSION, configured_model(), compute_input_version(thread, bookings)]
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()


def public(thread):
    return [
        m
        for m in thread.chronological()
        if m.deal_id == thread.deal_id and m.visibility == Visibility.EXTERNAL
    ]


def check(condition):
    if not condition:
        raise ValueError("Unsupported Codex reading")


def verify(thread, reading):
    """Independently reconstruct every permitted contractual fact from the actual words."""
    rows = public(thread)
    check(bool(rows))
    texts = {m.id: m.text for m in rows}
    check(reading.creator == thread.creator and reading.brand == rows[0].speaker)
    check(all(e.quote.strip() and e.quote in texts.get(e.message_id, "") for e in reading.evidence))
    check(len(reading.evidence) == len(texts))
    check({e.message_id for e in reading.evidence} == set(texts))
    promise = promised_reply(thread)
    check(reading.promised_reply_by == (promise[1]["due"] if promise else None))
    check(
        1 <= len(reading.strategies) <= 3 and len(reading.risks) <= 4 and len(reading.missing) <= 6
    )
    links, terms = [], []
    if reading.offer is not None:
        check(reading.blocker == "exclusivity_review" and reading.owed_by == Party.MANAGER)
        check(len(rows) in (2, 3) and not reading.missing)
        # A proposal requires the complete grammar, even if a quote happens to contain the number.
        facts = extract_local(thread.model_copy(update={"messages": rows[:2]}))
        facts_by_kind = {t.kind: t for t in facts.terms}
        check(set(facts_by_kind) == set(TermKind))
        duration = facts_by_kind[TermKind.EXCLUSIVITY_DAYS]
        requested = int(duration.value)
        floor = duration.min_value
        supersedes = None
        terms = list(facts.terms)
        if len(rows) == 3:
            update = rows[-1]
            check(
                update.speaker == reading.brand
                and re.fullmatch(
                    rf"Update from legal\. All {requested} days are mandatory, and we can't allow exceptions or move the launch\.",
                    update.text,
                )
            )
            supersedes = rows[1].id
            links.append((supersedes, update.id))
            floor = requested
            terms.append(
                Term(
                    kind=duration.kind,
                    state=TermState.CONFIRMED,
                    value=str(requested),
                    min_value=requested,
                    max_value=requested,
                    evidence=[Evidence(message_id=update.id, quote=update.text)],
                )
            )
        check(reading.superseded_message_id == supersedes)
        check(
            reading.offer
            == Offer(
                fee_usd=int(facts_by_kind[TermKind.FEE].value),
                launch=date.fromisoformat(facts_by_kind[TermKind.LAUNCH_DATE].value),
                category=facts_by_kind[TermKind.CATEGORY].value,
                deliverable=facts_by_kind[TermKind.DELIVERABLE].value,
                requested_days=requested,
                minimum_days=floor,
                requirement="mandatory" if floor == requested else "negotiable",
            )
        )
        blocker = K.NO_CONFLICT
        summary = "Compare the requested dates with signed commitments."
    else:
        check(reading.superseded_message_id is None and reading.blocker != "exclusivity_review")
        blocker = K(reading.blocker)
        status = {
            K.MISSING_BRIEF: (
                r"still putting the brief together",
                Party.BRAND,
                "Ask for the missing scope before quoting.",
            ),
            K.UNCERTAIN_BUDGET: (
                r"budget (?:is )?unconfirmed",
                Party.BRAND,
                "Confirm the budget before pricing.",
            ),
            K.MISSING_APPROVAL: (
                r"waiting for legal approval",
                Party.BRAND,
                "The brand still needs approval.",
            ),
            K.UNANSWERED_QUESTION: (
                r"\?",
                Party.MANAGER,
                "Confirm the answer before promising extra rights.",
            ),
            K.AWAITING_PROMISED_REPLY: (
                r"get back to you by",
                Party.BRAND,
                "Wait for the promised reply.",
            ),
            K.NEEDS_CLARIFICATION: (
                r".",
                Party.MANAGER,
                "Verify missing terms before proposing a deal.",
            ),
        }
        pattern, owner, summary = status[blocker]
        check(reading.owed_by == owner and re.search(pattern, rows[-1].text, re.I))
        check(
            not any("exclusiv" in m.text.lower() for m in rows) or blocker == K.NEEDS_CLARIFICATION
        )
        check(bool(promise) == (blocker == K.AWAITING_PROMISED_REPLY))
    return Extraction(
        deal_id=thread.deal_id,
        terms=terms,
        supersessions=links,
        diagnosis=Diagnosis(
            blocker=blocker, owed_by=reading.owed_by, summary=summary, evidence=reading.evidence
        ),
    )


def validate(saved, thread, bookings):
    check(saved.key == key_for(thread, bookings))
    check(configured_model() in ("auto", saved.model))
    extraction = verify(thread, saved.reading)
    result = analyze_thread(thread, bookings, extraction=extraction, backend="codex_cli")
    check(not result.rejected_quotes)
    if saved.reading.offer:
        check(result.feasibility.requested_days == saved.reading.offer.requested_days)
    return extraction, result


def read_saved(thread, bookings):
    path = directory() / (key_for(thread, bookings) + ".json")
    if not path.exists():
        return None
    check(not path.is_symlink() and path.stat().st_size <= 65536)
    saved = Saved.model_validate_json(path.read_bytes())
    return saved, validate(saved, thread, bookings)[0]


def details(saved, result):
    f = result.feasibility
    options = {
        "clarify": "Confirm any unclear terms in writing before agreeing.",
        "reopen": "Ask whether the brand would reopen the terms. Assume no change until confirmed.",
        "decline": "Decline if the brand cannot accommodate the signed commitment.",
        "rights": "Check channel, territory and duration with the creator before discussing licensing.",
        "brief": "Request a written scope and usage brief before pricing.",
        "approval": "Ask for a named approver and a decision date.",
        "wait": "Give the brand the full promised day to respond.",
    }
    if f.best and f.best.exclusivity_days > f.min_days and f.min_days in f.feasible_days:
        options["shorten"] = (
            f"Offer {f.min_days} days instead for more calendar flexibility. Keep fee and launch fixed."
        )
    approved = {"clarify"}
    if f.requested_days:
        approved.update(["reopen", "decline", "shorten"])
    else:
        approved.add(
            {
                K.MISSING_BRIEF: "brief",
                K.MISSING_APPROVAL: "approval",
                K.UNANSWERED_QUESTION: "rights",
                K.AWAITING_PROMISED_REPLY: "wait",
            }.get(result.extraction.diagnosis.blocker, "clarify")
        )
    strategies = [
        options[k]
        for k in dict.fromkeys(saved.reading.strategies)
        if k in approved and k in options
    ]
    return {
        "model": saved.model,
        "finished": saved.finished,
        "elapsed_ms": saved.elapsed_ms,
        "strategies": strategies or [options["clarify"]],
        "risks": saved.reading.risks,
        "missing": saved.reading.missing,
    }


def scenario_for(thread):
    count = sum(m.deal_id == thread.deal_id for m in thread.messages)
    return next((name for name, pair in SCENARIOS.items() if pair == (thread.deal_id, count)), None)


def available(thread, bookings):
    try:
        return (directory() / (key_for(thread, bookings) + ".json")).is_file()
    except OSError:
        return False


def personalize(saved, result):
    """Bind approval to the complete reply, including the selected, allowlisted opening."""
    body = result.draft.brand_facing_text
    if not body:
        return
    reading = saved.reading
    check(reading.brand in {"Northline", *(c.brand for c in fixtures.CASES.values())})
    text = f"Hi {reading.brand} team,\n\n{reading.opening} {body}"
    version = hashlib.sha256((result.input_version + text).encode()).hexdigest()[:24]
    result.input_version = version
    result.draft = result.draft.model_copy(
        update={"brand_facing_text": text, "input_version": version}
    )
