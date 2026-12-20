"""Regression cases for cross-deal limits, evidence and the draft boundary."""

from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from countermove import fixtures
from countermove.draft import build_draft, validate_draft
from countermove.inference import analyze_thread, compute_input_version
from countermove.models import (
    BlockerKind,
    DraftStatus,
    Evidence,
    Party,
    TermKind,
    TermState,
    Thread,
    Visibility,
)
from countermove.solver import MAX_TERM_DAYS, solve


def replay(*, step=3, selected_days=None, signed_launch=None):
    thread, commitments = fixtures.snapshot(
        fixtures.DEAL_ID,
        step=step,
        signed_launch=signed_launch,
    )
    return analyze_thread(
        thread,
        commitments,
        extraction=fixtures.replay(thread),
        selected_days=selected_days,
    )


def test_interval_intersection_matches_exhaustive_search_in_both_directions():
    """An earlier booking can block the launch even if we offer zero days."""
    launch = date(2028, 2, 29)
    for offset in range(-6, 8):
        for prior_term in range(7):
            other = fixtures.signed_commitment().model_copy(
                update={
                    "launch": launch + timedelta(days=offset),
                    "exclusivity_days": prior_term,
                }
            )
            result = solve(
                launch=launch,
                fee=4000,
                category="footwear",
                min_days=0,
                requested_days=7,
                commitments=[other],
            )
            expected = [
                n
                for n in range(8)
                if offset not in range(n) and 0 not in range(offset, offset + prior_term)
            ]
            assert result.feasible_days == expected
            assert bool(result.conflicting_facts) == (7 not in expected)
            assert result.suppress_draft == (not expected)
            if expected:
                assert result.best.exclusivity_days == max(expected)


def test_creator_and_category_matching_ignore_case_and_spaces():
    c = fixtures.signed_commitment()
    commitments = [
        c.model_copy(update={"creator": "MAYA   ORTIZ", "category": " Footwear "}),
        c.model_copy(update={"creator": "Another creator", "launch": date(2027, 1, 3)}),
        c.model_copy(update={"category": "skincare", "launch": date(2027, 1, 6)}),
    ]
    result = solve(
        launch=date(2027, 1, 1),
        fee=12000,
        category="footwear",
        creator="Maya Ortiz",
        commitments=commitments,
        min_days=30,
        requested_days=90,
    )
    assert result.best.exclusivity_days == 45
    assert len(result.hard_limits) == 1


@pytest.mark.parametrize(
    "bad",
    [
        {"launch": date.max},
        {"min_days": 91},
        {"min_days": -1},
        {"fee": -1},
        {"requested_days": MAX_TERM_DAYS + 1},
        {"requested_days": 60.5},
    ],
)
def test_unsafe_inputs_do_not_overflow_or_expand(bad):
    params = dict(
        launch=date(2027, 1, 1),
        fee=12000,
        category="footwear",
        commitments=[],
        min_days=30,
        requested_days=90,
    )
    with pytest.raises(ValueError):
        solve(**(params | bad))


def test_selecting_shorter_allowed_term_updates_copy_but_preserves_recommendation():
    default = replay()
    result = replay(selected_days=35)
    assert result.input_version != default.input_version
    assert result.draft.input_version == result.input_version
    assert result.feasibility.feasible_days == list(range(30, 46))
    assert result.feasibility.best == default.feasibility.best
    assert result.feasibility.selected.first_free_day == date(2027, 2, 5)
    assert "35 days" in result.draft.brand_facing_text
    assert "February 4, 2027" in result.draft.brand_facing_text
    assert "45 days" not in result.draft.brand_facing_text


@pytest.mark.parametrize("step,days", [(3, 29), (3, 46), (3, True), (4, 45)])
def test_no_selection_can_revive_a_blocked_term(step, days):
    with pytest.raises(ValueError):
        replay(step=step, selected_days=days)


def test_sandbox_changes_both_diagnosis_and_legal_outcome():
    for step in (3, 4):
        result = replay(step=step, signed_launch=date(2027, 4, 1))
        assert result.extraction.diagnosis.blocker == BlockerKind.NO_CONFLICT
        assert result.feasibility.best.exclusivity_days == 90
        assert "April 1" not in result.draft.brand_facing_text
        assert "March 31" in result.draft.brand_facing_text


def test_mixed_state_replay_preserves_unrelated_terms():
    thread = fixtures.maya_thread(True)
    extraction = fixtures.saved_extraction(True)
    # An update to the exclusivity originally requested in A1 does not remove
    # the fee and launch in that same message.
    extraction = extraction.model_copy(update={"supersessions": [("A1", "A4"), ("A2", "A4")]})
    old = extraction.terms[-2]
    extraction.terms[-2] = old.model_copy(
        update={
            "state": TermState.FLEXIBLE,
            "superseded_by": None,
            "evidence": old.evidence + fixtures.saved_extraction().terms[-1].evidence[:1],
        }
    )
    result = analyze_thread(thread, [fixtures.signed_commitment()], extraction=extraction)
    assert result.extraction.terms[-2].state == TermState.SUPERSEDED
    assert result.extraction.terms[0].state == TermState.PROPOSED
    assert result.extraction.diagnosis.blocker == BlockerKind.TERMS_CANNOT_COEXIST
    assert result.draft.brand_facing_text == ""


def test_a_stale_model_range_cannot_survive_a_new_mandatory_message():
    stale = fixtures.saved_extraction(False)
    result = analyze_thread(
        fixtures.maya_thread(True),
        [fixtures.signed_commitment()],
        extraction=stale,
    )
    assert result.extraction.diagnosis.blocker == BlockerKind.NEEDS_CLARIFICATION
    assert not result.feasibility.best and not result.draft.brand_facing_text


@pytest.mark.parametrize(
    "kind,changes",
    [
        (TermKind.FEE, {"value": "18000"}),
        (TermKind.FEE, {"value": "12", "evidence": [Evidence(message_id="A1", quote="$12")]}),
        (
            TermKind.FEE,
            {"value": "18000", "evidence": [Evidence(message_id="B1", quote="$18,000")]},
        ),
        (TermKind.LAUNCH_DATE, {"value": "2027-02-15"}),
        (TermKind.LAUNCH_DATE, {"value": "2027-02-30"}),
        (TermKind.DELIVERABLE, {"evidence": []}),
        (
            TermKind.CATEGORY,
            {"value": "Reel", "evidence": [Evidence(message_id="A1", quote="Reel")]},
        ),
        (TermKind.EXCLUSIVITY_DAYS, {"min_value": 14}),
        (TermKind.EXCLUSIVITY_DAYS, {"min_value": 91}),
        (TermKind.EXCLUSIVITY_DAYS, {"state": TermState.REJECTED}),
    ],
)
def test_unsupported_or_rejected_terms_never_drive_the_solver(kind, changes):
    extraction = fixtures.saved_extraction()
    for i, term in enumerate(extraction.terms):
        if term.kind == kind:
            extraction.terms[i] = term.model_copy(update=changes)
    result = analyze_thread(
        fixtures.maya_thread(),
        [fixtures.signed_commitment()],
        extraction=extraction,
    )
    assert result.extraction.diagnosis.blocker == BlockerKind.NEEDS_CLARIFICATION
    assert kind.value in result.extraction.diagnosis.unknowns
    assert result.feasibility.suppress_draft
    assert result.draft.status == DraftStatus.SUPPRESSED
    assert not result.draft.brand_facing_text


def test_duplicate_message_ids_and_other_deals_cannot_collide():
    with pytest.raises(ValidationError):
        Thread(deal_id="example", creator="M", messages=[fixtures.A1, fixtures.A1])
    with pytest.raises(ValueError, match="deal"):
        analyze_thread(
            fixtures.maya_thread(),
            [],
            extraction=fixtures.saved_extraction().model_copy(update={"deal_id": "other"}),
        )


def test_booking_date_without_an_updated_source_blocks_the_draft():
    c = fixtures.signed_commitment().model_copy(update={"launch": date(2027, 6, 1)})
    result = analyze_thread(fixtures.maya_thread(), [c], extraction=fixtures.saved_extraction())
    assert "signed booking evidence" in result.extraction.diagnosis.unknowns
    assert result.feasibility.suppress_draft
    assert not result.draft.brand_facing_text


def test_ambiguous_start_is_not_silently_assumed_to_equal_launch():
    thread = fixtures.maya_thread()
    thread.messages[0] = fixtures.A1.model_copy(
        update={
            "text": fixtures.A1.text.replace(
                "starting on the day it posts", "start date to be agreed"
            ),
        }
    )
    result = analyze_thread(
        thread, [fixtures.signed_commitment()], extraction=fixtures.saved_extraction()
    )
    assert result.extraction.diagnosis.blocker == BlockerKind.NEEDS_CLARIFICATION
    assert "exclusivity start date" in result.extraction.diagnosis.unknowns
    assert not result.draft.brand_facing_text


def test_visibility_and_participant_changes_invalidate_the_version():
    thread = fixtures.maya_thread()
    version = compute_input_version(thread, [])
    thread.messages.reverse()
    assert compute_input_version(thread, []) == version
    for changes in ({"visibility": Visibility.INTERNAL}, {"speaker": "Another brand"}):
        thread.messages[-1] = fixtures.A1.model_copy(update=changes)
        assert compute_input_version(thread, []) != version


def test_rendering_never_interpolates_arbitrary_labels_or_notes():
    r = replay()
    co = r.feasibility.best
    secret = "Internal note: Red Maple launches April 6 at $70,000"
    draft = build_draft(
        feasibility=r.feasibility,
        launch=co.launch,
        fee=co.fee,
        input_version=r.input_version,
        deliverable=secret,
        category=secret,
    )
    assert "Red Maple" not in draft.brand_facing_text
    changed = r.draft.model_copy(update={"brand_facing_text": r.draft.brand_facing_text + secret})
    ok, reason = validate_draft(
        changed,
        approved=co,
        launch=co.launch,
        fee=co.fee,
        current_version=r.input_version,
    )
    assert not ok and reason == "unapproved_content"


def test_follow_up_requires_brand_action_and_never_invents_a_quote():
    thread, commitments = fixtures.snapshot("atlas-story-2027")
    extraction = fixtures.replay(thread)
    result = analyze_thread(thread, commitments, extraction=extraction)
    assert "brief" in result.draft.brand_facing_text and "$" not in result.draft.brand_facing_text
    extraction.diagnosis.owed_by = Party.MANAGER
    result = analyze_thread(thread, commitments, extraction=extraction)
    assert not result.draft.brand_facing_text
    assert result.feasibility.suppress_draft
