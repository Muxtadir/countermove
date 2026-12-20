"""Deterministic solver tests — the date math and feasibility rules.

Covers the required cases: 45 vs 46 days, the 30-day minimum boundary, an
unrelated category, two overlapping commitments, and the sandbox recompute
values (Feb 10 -> 40, Jan 31 -> 30, Jan 30 -> 29 fails).
"""

from datetime import date

from countermove.models import Commitment, Visibility
from countermove.solver import day_is_blocked, solve

LAUNCH = date(2027, 1, 1)
FEE = 12_000


def _fieldwork(launch: date = date(2027, 2, 15), category: str = "footwear") -> Commitment:
    return Commitment(
        deal_id="fieldwork",
        brand="Fieldwork",
        category=category,
        launch=launch,
        fee=18_000,
        exclusivity_days=0,
        visibility=Visibility.INTERNAL,
    )


def test_day_boundary_end_is_allowed():
    # Term of 45 days from Jan 1 blocks [Jan 1, Feb 15); Feb 15 is the end boundary.
    assert day_is_blocked(date(2027, 2, 14), LAUNCH, 45) is True
    assert day_is_blocked(date(2027, 2, 15), LAUNCH, 45) is False  # end boundary allowed


def test_45_feasible_46_not():
    res = solve(
        launch=LAUNCH,
        fee=FEE,
        requested_days=90,
        min_days=30,
        category="footwear",
        commitments=[_fieldwork()],
    )
    assert 45 in res.feasible_days
    assert 46 not in res.feasible_days
    assert res.best is not None
    assert res.best.exclusivity_days == 45  # longest feasible
    assert res.best.exclusivity_end_inclusive == date(2027, 2, 14)
    assert res.best.first_free_day == date(2027, 2, 15)
    assert res.best.fee == FEE and res.best.launch == LAUNCH  # locked


def test_single_word_change_flips_outcome():
    # Only the requested day count differs by one; 45 is the last safe day.
    safe = solve(
        launch=LAUNCH,
        fee=FEE,
        requested_days=45,
        min_days=45,
        category="footwear",
        commitments=[_fieldwork()],
    )
    unsafe = solve(
        launch=LAUNCH,
        fee=FEE,
        requested_days=46,
        min_days=46,
        category="footwear",
        commitments=[_fieldwork()],
    )
    assert safe.best is not None and safe.best.exclusivity_days == 45
    assert unsafe.best is None and unsafe.suppress_draft is True


def test_30_day_minimum_boundary():
    # Move signed booking to Jan 31: longest feasible is exactly 30 (the min).
    res = solve(
        launch=LAUNCH,
        fee=FEE,
        requested_days=90,
        min_days=30,
        category="footwear",
        commitments=[_fieldwork(date(2027, 1, 31))],
    )
    assert res.best is not None
    assert res.best.exclusivity_days == 30
    # Jan 30: longest feasible would be 29 < min 30 -> empty set, suppress.
    res2 = solve(
        launch=LAUNCH,
        fee=FEE,
        requested_days=90,
        min_days=30,
        category="footwear",
        commitments=[_fieldwork(date(2027, 1, 30))],
    )
    assert res2.feasible_days == []
    assert res2.best is None
    assert res2.suppress_draft is True
    assert res2.conflicting_facts  # names the specific conflict


def test_sandbox_recompute_values():
    cases = {date(2027, 2, 10): 40, date(2027, 1, 31): 30}
    for d, expected in cases.items():
        res = solve(
            launch=LAUNCH,
            fee=FEE,
            requested_days=90,
            min_days=30,
            category="footwear",
            commitments=[_fieldwork(d)],
        )
        assert res.best is not None and res.best.exclusivity_days == expected
    # Jan 30 -> 29 fails the 30-day minimum.
    res = solve(
        launch=LAUNCH,
        fee=FEE,
        requested_days=90,
        min_days=30,
        category="footwear",
        commitments=[_fieldwork(date(2027, 1, 30))],
    )
    assert res.best is None


def test_unrelated_category_does_not_constrain():
    # A beauty booking on Feb 15 does not block a footwear exclusivity term.
    res = solve(
        launch=LAUNCH,
        fee=FEE,
        requested_days=90,
        min_days=30,
        category="footwear",
        commitments=[_fieldwork(category="beauty")],
    )
    assert res.best is not None
    assert res.best.exclusivity_days == 90  # full request feasible


def test_two_overlapping_commitments_satisfy_all():
    # Two footwear bookings: Feb 15 and Jan 20. The tighter one (Jan 20) wins.
    c1 = _fieldwork(date(2027, 2, 15))
    c2 = _fieldwork(date(2027, 1, 20))
    c2 = c2.model_copy(update={"brand": "Other", "deal_id": "other"})
    res = solve(
        launch=LAUNCH,
        fee=FEE,
        requested_days=90,
        min_days=10,
        category="footwear",
        commitments=[c1, c2],
    )
    # Jan 20 is day 19 from Jan 1; longest term that leaves Jan 20 free is 19.
    assert res.best is not None
    assert res.best.exclusivity_days == 19
    assert day_is_blocked(date(2027, 1, 20), LAUNCH, 19) is False
    assert day_is_blocked(date(2027, 1, 20), LAUNCH, 20) is True
