"""Typed data model for Countermove.

Everything the engine produces is typed and validated with pydantic. The
central discipline: every *material fact* carries the message id it came from
AND the exact source quote, and quotes are rejected unless they appear verbatim
in that message's text (see ``quotes.py``).

Design notes
------------
- Dates are plain calendar dates (``datetime.date``). All parties share one
  local calendar, so there are no timezones here on purpose.
- Term states are modelled separately (confirmed / proposed / flexible /
  rejected / superseded) so we can reconstruct the state of the world at any
  message without a newer *proposal* clobbering a signed *commitment*.
- Monetary amounts are integer minor-unit-free dollars for this fixture; we keep
  them as ints to avoid float drift and never do probability math on them.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


# --------------------------------------------------------------------------- #
# Inputs                                                                       #
# --------------------------------------------------------------------------- #
class Visibility(StrEnum):
    """Whether a message may ever reach the other brand."""

    EXTERNAL = "external"  # brand <-> manager correspondence
    INTERNAL = "internal"  # notes, signed bookings, private creator messages


class Message(BaseModel):
    """One message in a deal thread. This is untrusted input text."""

    id: str = Field(..., min_length=1)
    speaker: str = Field(..., min_length=1)
    # ISO date the message was authored. Used only for ordering, not math.
    timestamp: date
    text: str = Field(..., min_length=1)
    visibility: Visibility = Visibility.EXTERNAL
    # Which deal this message belongs to. Lets one thread reference a signed
    # booking from a *different* deal (the cross-deal check).
    deal_id: str = Field(..., min_length=1)

    model_config = {"frozen": True}


class Thread(BaseModel):
    """An ordered collection of messages for one focal deal."""

    deal_id: str = Field(min_length=1)
    creator: str = Field(min_length=1)
    messages: list[Message]

    @field_validator("messages")
    @classmethod
    def _non_empty(cls, v: list[Message]) -> list[Message]:
        if not v:
            raise ValueError("thread must have at least one message")
        if len({message.id for message in v}) != len(v):
            raise ValueError("message IDs must be unique within a thread")
        return v

    def chronological(self) -> list[Message]:
        """Messages sorted by (timestamp, id) — stable and deterministic."""
        return sorted(self.messages, key=lambda m: (m.timestamp, m.id))


# --------------------------------------------------------------------------- #
# Facts & evidence                                                             #
# --------------------------------------------------------------------------- #
class Evidence(BaseModel):
    """A pointer into a message plus the exact quote it supports.

    ``quote`` MUST appear verbatim in the referenced message. The validator in
    ``quotes.py`` enforces this against the real thread; this model only holds
    the pair.
    """

    message_id: str = Field(..., min_length=1)
    quote: str = Field(..., min_length=1)
    model_config = {"extra": "forbid"}


class TermState(StrEnum):
    CONFIRMED = "confirmed"  # signed / binding
    PROPOSED = "proposed"  # offered, not agreed
    FLEXIBLE = "flexible"  # a range the party will accept
    REJECTED = "rejected"
    SUPERSEDED = "superseded"  # replaced by a later message


class TermKind(StrEnum):
    FEE = "fee"
    LAUNCH_DATE = "launch_date"
    EXCLUSIVITY_DAYS = "exclusivity_days"
    CATEGORY = "category"
    DELIVERABLE = "deliverable"


class Term(BaseModel):
    """A single negotiable or committed term, with its state and evidence.

    For an exclusivity term that is *flexible*, ``min_value`` / ``max_value``
    carry the accepted range (e.g. "at least 30, prefer 90").
    """

    kind: TermKind
    state: TermState
    # The headline value (days, dollars, or an ISO date string / label).
    value: str | None = None
    min_value: int | None = Field(default=None, ge=0, strict=True)
    max_value: int | None = Field(default=None, ge=0, strict=True)
    evidence: list[Evidence] = Field(default_factory=list)
    # If this term was superseded, the id of the message that superseded it.
    superseded_by: str | None = None

    model_config = {"frozen": True, "extra": "forbid"}


class Commitment(BaseModel):
    """A binding booking that constrains feasibility (e.g. the signed deal).

    ``exclusivity_days`` is the blocked window length. A commitment is a hard
    limit; the solver never moves or overwrites one.
    """

    deal_id: str = Field(min_length=1)
    # Omitted for single-creator sources, in which case the thread's creator applies.
    creator: str | None = Field(default=None, min_length=1)
    brand: str = Field(min_length=1)
    category: str = Field(min_length=1)
    launch: date
    fee: int = Field(ge=0, strict=True)
    exclusivity_days: int = Field(ge=0, strict=True)
    visibility: Visibility = Visibility.INTERNAL
    evidence: list[Evidence] = Field(default_factory=list)

    model_config = {"frozen": True}


# --------------------------------------------------------------------------- #
# Diagnosis                                                                    #
# --------------------------------------------------------------------------- #
class BlockerKind(StrEnum):
    NO_CONFLICT = "no_conflict"
    MISSING_BRIEF = "missing_brief"
    UNCERTAIN_BUDGET = "uncertain_budget"
    MISSING_APPROVAL = "missing_approval"
    OVERDUE_REPLY = "overdue_reply"
    OVERDUE_ASSETS = "overdue_assets"
    UNANSWERED_QUESTION = "unanswered_question"
    AWAITING_PROMISED_REPLY = "awaiting_promised_reply"  # reply date not yet passed
    EXCLUSIVITY_CONFLICT = "exclusivity_conflict"
    TERMS_CANNOT_COEXIST = "terms_cannot_coexist"
    NEEDS_CLARIFICATION = "needs_clarification"  # ambiguous terms -> route to clarify


class Party(StrEnum):
    BRAND = "brand"
    MANAGER = "manager"
    CREATOR = "creator"
    UNKNOWN = "unknown"


class Diagnosis(BaseModel):
    """Why the deal is stalled and who owes the next action."""

    blocker: BlockerKind
    summary: str
    owed_by: Party
    evidence: list[Evidence] = Field(default_factory=list)
    # Terms the engine could not resolve; surfaced as "unknown" not guessed.
    unknowns: list[str] = Field(default_factory=list)
    model_config = {"extra": "forbid"}


# --------------------------------------------------------------------------- #
# Extraction (what the LLM / fixture returns)                                  #
# --------------------------------------------------------------------------- #
class Extraction(BaseModel):
    """Typed output of reading a thread chronologically.

    This is exactly what both backends (fixture replay and live LLM) must
    produce. It is validated before anything downstream trusts it.
    """

    deal_id: str
    terms: list[Term] = Field(default_factory=list)
    diagnosis: Diagnosis
    # Supersession links: (older_message_id, newer_message_id).
    supersessions: list[tuple[str, str]] = Field(default_factory=list)

    model_config = {"frozen": True, "extra": "forbid"}


# --------------------------------------------------------------------------- #
# Feasibility / solver output                                                  #
# --------------------------------------------------------------------------- #
class HardLimit(BaseModel):
    """One binding constraint and the source behind it."""

    description: str
    source: Evidence


class Counteroffer(BaseModel):
    """A feasible change the solver found, minimised from the request."""

    exclusivity_days: int
    launch: date
    fee: int
    # Inclusive last day of the exclusivity window, for human display.
    exclusivity_end_inclusive: date
    # First day on which the creator is free again (exclusive, = launch + N).
    first_free_day: date
    changed_from_request: dict[str, str] = Field(default_factory=dict)


class FeasibilityResult(BaseModel):
    """Result of the deterministic solver.

    ``feasible`` days is the set of whole-day exclusivity terms that satisfy
    every applicable commitment. ``best`` is the longest feasible term (closest
    to what the brand requested) or ``None`` when the set is empty.
    """

    requested_days: int
    min_days: int
    feasible_days: list[int]
    best: Counteroffer | None = None
    # A manager can choose a shorter allowed term without losing the recommendation.
    selected: Counteroffer | None = None
    hard_limits: list[HardLimit] = Field(default_factory=list)
    conflicting_facts: list[str] = Field(default_factory=list)
    # When True, downstream MUST suppress any brand-facing draft (fail closed).
    suppress_draft: bool = False


# --------------------------------------------------------------------------- #
# Draft                                                                        #
# --------------------------------------------------------------------------- #
class DraftStatus(StrEnum):
    READY_FOR_REVIEW = "ready_for_review"
    SUPPRESSED = "suppressed"  # empty feasible set / fail closed
    INVALIDATED = "invalidated"  # input changed after this draft was made


class Draft(BaseModel):
    """A brand-facing message for MANAGER REVIEW. Never auto-sent."""

    status: DraftStatus
    # Which input version this draft belongs to. A late model response carrying
    # an older version is refused so it cannot restore an outdated offer.
    input_version: str
    brand_facing_text: str
    internal_explanation: str
    # Fields that were allowed into the brand-facing prompt (the allowlist).
    allowed_fields: list[str] = Field(default_factory=list)
    reason_if_blocked: str | None = None


LeakField = Literal["signed_brand", "signed_fee", "signed_date", "internal_note"]
