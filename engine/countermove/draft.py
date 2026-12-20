"""Produce review-only drafts from validated public fields and fixed copy.

No model-written text, source quotes or private booking data enter the outgoing
template. Validation reconstructs it completely to catch even appended text.
"""

from __future__ import annotations

from datetime import date, timedelta

from .models import (
    BlockerKind,
    Counteroffer,
    Diagnosis,
    Draft,
    DraftStatus,
    FeasibilityResult,
    Party,
)

BRAND_VISIBLE_ALLOWLIST = [
    "launch_date",
    "fee",
    "exclusivity_days",
    "exclusivity_end_inclusive",
    "deliverable",
    "category",
]

# Unrecognized labels get generic wording. Never interpolate free-form text.
_CATEGORIES = {
    "footwear",
    "apparel",
    "beauty",
    "skincare",
    "fitness",
    "technology",
    "food",
    "beverage",
    "travel",
    "fashion",
    "sportswear",
    "electronics",
}
_DELIVERABLES = {
    "one reel": "one Reel",
    "1 reel": "one Reel",
    "a reel": "a Reel",
    "one story": "one Story",
    "one post": "one post",
    "one video": "one video",
    "one instagram reel": "one Instagram Reel",
    "one tiktok": "one TikTok",
}
_FOLLOW_UPS = {
    BlockerKind.OVERDUE_REPLY: "Checking in on the decision you mentioned. Do you have an update, or is there anything you need from us before you can confirm?",
    BlockerKind.MISSING_BRIEF: "Could you share the campaign brief, including the deliverables, usage rights and target dates? We can put together a quote once we have those details.",
    BlockerKind.UNCERTAIN_BUDGET: "Could you confirm the budget range for this campaign? That will help us suggest a scope that fits.",
    BlockerKind.MISSING_APPROVAL: "Could you confirm whether the proposal has been approved, or let us know what you still need from us?",
}


def _display(d: date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def proposal_text(co: Counteroffer, deliverable: str, category: str) -> str:
    scope = _DELIVERABLES.get(deliverable.casefold(), "the proposed deliverables")
    label = category.casefold() if category.casefold() in _CATEGORIES else "category"
    if co.exclusivity_days:
        length = "1 day" if co.exclusivity_days == 1 else f"{co.exclusivity_days} days"
        terms = (
            f"{length} of {label} exclusivity starting that day "
            f"and running through {_display(co.exclusivity_end_inclusive)}, inclusive"
        )
    else:
        terms = "no exclusivity"
    return f"{scope} on {_display(co.launch)} at ${co.fee:,}, with {terms}"


def _render(co: Counteroffer, deliverable: str, category: str) -> str:
    return (
        f"Could we keep {proposal_text(co, deliverable, category)}? "
        "If that works, please send the terms for review."
    )


def blocked_draft(input_version: str, reason: str, detail: str) -> Draft:
    return Draft(
        status=DraftStatus.SUPPRESSED,
        input_version=input_version,
        brand_facing_text="",
        internal_explanation=detail,
        reason_if_blocked=reason,
    )


def follow_up(diagnosis: Diagnosis, input_version: str) -> Draft:
    """Only request missing information. Never quote a fee, accept or commit."""
    if diagnosis.blocker == BlockerKind.AWAITING_PROMISED_REPLY:
        return blocked_draft(
            input_version, "awaiting_reply", "Wait until the promised reply is due."
        )
    if diagnosis.blocker in _FOLLOW_UPS and diagnosis.owed_by == Party.BRAND and diagnosis.evidence:
        return Draft(
            status=DraftStatus.READY_FOR_REVIEW,
            input_version=input_version,
            brand_facing_text=_FOLLOW_UPS[diagnosis.blocker],
            internal_explanation="This asks the brand for missing information without offering terms.",
        )
    return blocked_draft(input_version, "needs_review", "Review the open question before replying.")


def build_draft(
    *,
    feasibility: FeasibilityResult,
    fee: int,
    launch: date,
    deliverable: str,
    input_version: str,
    category: str = "footwear",
) -> Draft:
    co = feasibility.selected or feasibility.best
    if feasibility.suppress_draft or co is None:
        return blocked_draft(
            input_version,
            "empty_feasible_set",
            "No permitted term clears all bookings. " + " ".join(feasibility.conflicting_facts),
        )
    if co.exclusivity_days not in feasibility.feasible_days:
        return blocked_draft(
            input_version, "infeasible_selection", "Recheck the selected duration."
        )

    length = f"{co.exclusivity_days} day" + ("s" if co.exclusivity_days != 1 else "")
    if co == feasibility.best:
        reason = f"The longest permitted term is {length}."
    else:
        reason = f"You selected {length} within the permitted range."
    if co.exclusivity_days:
        reason += f" Restrictions lift on {_display(co.first_free_day)}."

    draft = Draft(
        status=DraftStatus.READY_FOR_REVIEW,
        input_version=input_version,
        brand_facing_text=_render(co, deliverable, category),
        internal_explanation=reason + " Fee and launch stay fixed. The brand has yet to confirm.",
        allowed_fields=list(BRAND_VISIBLE_ALLOWLIST),
    )
    ok, issue = validate_draft(
        draft,
        approved=co,
        fee=fee,
        launch=launch,
        current_version=input_version,
        deliverable=deliverable,
        category=category,
    )
    if not ok:
        return blocked_draft(
            input_version, issue, "The draft failed validation. Recheck the proposal."
        )
    return draft


def validate_draft(
    draft: Draft,
    *,
    approved: Counteroffer,
    fee: int,
    launch: date,
    current_version: str,
    deliverable: str = "one Reel",
    category: str = "footwear",
) -> tuple[bool, str]:
    """Accept exactly the current, authorized rendering of the solver's offer."""
    if draft.input_version != current_version:
        return False, "stale_input_version"
    if draft.status != DraftStatus.READY_FOR_REVIEW:
        return False, "not_ready"
    if approved.fee != fee:
        return False, "fee_not_approved"
    if approved.launch != launch:
        return False, "launch_not_approved"
    if (approved.first_free_day - launch).days != approved.exclusivity_days or (
        approved.exclusivity_end_inclusive - approved.first_free_day != -timedelta(days=1)
    ):
        return False, "exclusivity_end_mismatch"
    if draft.brand_facing_text != _render(approved, deliverable, category):
        return False, "unapproved_content"
    return True, "ok"


def contains_private_leak(text: str) -> list[str]:
    """Regression helper for the original Maya fixture only, never a send gate."""
    tokens = ["Fieldwork", "18,000", "18000", "$18", "February 15", "Feb 15"]
    return [token for token in tokens if token.casefold() in text.casefold()]
