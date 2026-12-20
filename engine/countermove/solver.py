"""Deterministic feasibility solver. NO LLM, NO probability math.

The brand asks for a category-exclusivity term of N days starting at launch. For
this fixture a term of N days blocks the half-open interval

    [launch, launch + N days)

so the creator is free again on ``launch + N``. A competing sponsored
booking is allowed if its launch date is NOT inside any blocked interval; a
booking exactly on the exclusivity END boundary (``launch + N``) is allowed.

Intersect each applicable booking's limit with the acceptable durations.
The best counteroffer is the longest feasible term, keeping fee and launch
exactly as requested. A manager may select another term inside this range.

If no term is feasible, we return an empty set, name the specific conflicting
facts, and set ``suppress_draft`` so no brand-facing offer can be generated.
"""

from __future__ import annotations

from datetime import date, timedelta

from .models import (
    Commitment,
    Counteroffer,
    FeasibilityResult,
    HardLimit,
)


def blocked_interval(launch: date, exclusivity_days: int) -> tuple[date, date]:
    """Return the half-open blocked interval [start, end) for a term.

    ``end`` is the first free day (launch + N). The inclusive last blocked day
    is ``end - 1``.
    """
    if exclusivity_days < 0:
        raise ValueError("exclusivity_days must be >= 0")
    if exclusivity_days > (date.max - launch).days:
        raise ValueError("exclusivity period exceeds the calendar")
    return launch, launch + timedelta(days=exclusivity_days)


def day_is_blocked(day: date, launch: date, exclusivity_days: int) -> bool:
    """True iff a booking on ``day`` falls inside [launch, launch + N).

    A booking exactly on the END boundary (launch + N) is NOT blocked.
    """
    if exclusivity_days < 0:
        raise ValueError("exclusivity_days must be >= 0")
    return 0 <= (day - launch).days < exclusivity_days


def _key(name: str) -> str:
    return " ".join(name.split()).casefold()


def applicable_commitments(
    commitments: list[Commitment], category: str, creator: str | None = None
) -> list[Commitment]:
    """Callers with a mixed roster must supply the focal creator."""
    return [
        c
        for c in commitments
        if _key(c.category) == _key(category)
        and (creator is None or c.creator is None or _key(c.creator) == _key(creator))
    ]


def _limit(booking: Commitment, launch: date) -> int | None:
    """Maximum safe duration. A negative cap rules out even a zero-day term."""
    if day_is_blocked(launch, booking.launch, booking.exclusivity_days):
        return -1  # The existing deal already blocks our launch.
    gap = (booking.launch - launch).days
    return gap if gap >= 0 else None


def term_is_feasible(
    launch: date,
    exclusivity_days: int,
    commitments: list[Commitment],
    category: str,
    creator: str | None = None,
) -> tuple[bool, list[str]]:
    """Check both directions. Either deal can restrict the other's launch."""
    _, end = blocked_interval(launch, exclusivity_days)
    conflicts: list[str] = []
    for c in applicable_commitments(commitments, category, creator):
        cap = _limit(c, launch)
        if cap is None or cap >= exclusivity_days:
            continue
        if cap < 0:
            conflicts.append(
                f"{c.brand} has {c.exclusivity_days} days of exclusivity from "
                f"{c.launch}, blocking the proposed {launch} launch."
            )
        else:
            conflicts.append(
                f"A {exclusivity_days}-day term blocks through {end - timedelta(days=1)}, "
                f"covering the {c.brand} booking on {c.launch}."
            )
    return not conflicts, conflicts


def _offer(launch: date, fee: int, days: int, requested: int) -> Counteroffer:
    _, end = blocked_interval(launch, days)
    return Counteroffer(
        exclusivity_days=days,
        launch=launch,
        fee=fee,
        exclusivity_end_inclusive=end - timedelta(days=1),
        first_free_day=end,
        changed_from_request=(
            {"exclusivity_days": f"{requested} -> {days}"} if days != requested else {}
        ),
    )


# Limit the size of the explicitly enumerated JSON response to ~100 years.
MAX_TERM_DAYS = 36_600


def solve(
    *,
    launch: date,
    fee: int,
    requested_days: int,
    min_days: int,
    category: str,
    commitments: list[Commitment],
    creator: str | None = None,
    selected_days: int | None = None,
) -> FeasibilityResult:
    """Intersect each booking's upper bound, preserving every feasible day.

    For a fixed launch, increasing exclusivity only adds blocked dates. Signed
    commitments therefore constrain the upper bound or rule out every offer.
    """
    if any(type(n) is not int for n in (fee, min_days, requested_days)):
        raise ValueError("fee and durations must be whole numbers")
    if fee < 0 or not category.strip():
        raise ValueError("a nonnegative fee and category are required")
    if not 0 <= min_days <= requested_days <= MAX_TERM_DAYS:
        raise ValueError(f"expected 0 <= min_days <= requested_days <= {MAX_TERM_DAYS}")
    if min_days == 0 and launch == date.min:
        raise ValueError("zero-day end precedes the calendar")

    bookings = applicable_commitments(commitments, category, creator)
    _, conflicts = term_is_feasible(launch, requested_days, bookings, category)
    upper = requested_days
    limits = []
    for c in bookings:
        cap = _limit(c, launch)
        if cap is not None:
            upper = min(upper, cap)
        if c.evidence:
            limits.append(
                HardLimit(
                    description=f"The signed {c.brand} {c.category} booking on {c.launch} is fixed.",
                    source=c.evidence[0],
                )
            )

    if selected_days is not None and (
        type(selected_days) is not int or not min_days <= selected_days <= upper
    ):
        raise ValueError("selected_days must be in the feasible range")

    feasible_days = list(range(min_days, upper + 1))
    best = _offer(launch, fee, upper, requested_days) if feasible_days else None
    selected = best if selected_days is None else _offer(launch, fee, selected_days, requested_days)
    return FeasibilityResult(
        requested_days=requested_days,
        min_days=min_days,
        feasible_days=feasible_days,
        best=best,
        selected=selected,
        hard_limits=limits,
        conflicting_facts=list(dict.fromkeys(conflicts)),
        suppress_draft=best is None,
    )
