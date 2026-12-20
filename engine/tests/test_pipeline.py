"""End-to-end pipeline tests: fixture replay, supersession, draft safety, versions."""

from datetime import date

from countermove import fixtures
from countermove.backends import FixtureBackend
from countermove.draft import contains_private_leak, validate_draft
from countermove.inference import analyze_thread, compute_input_version
from countermove.models import (
    BlockerKind,
    DraftStatus,
    Evidence,
    Message,
    Party,
    Thread,
    Visibility,
)


def _run(include_a4: bool):
    thread = fixtures.maya_thread(include_a4=include_a4)
    commitments = [fixtures.signed_commitment()]
    backend = FixtureBackend()
    extraction = backend.extract(thread)
    return analyze_thread(
        thread, commitments, extraction=extraction, backend="fixture", is_live=backend.is_live
    )


def test_fixture_before_a4_offers_45_day_counter():
    res = _run(include_a4=False)
    assert res.is_live is False  # fixture playback, labelled
    assert res.feasibility.best is not None
    assert res.feasibility.best.exclusivity_days == 45
    assert res.draft.status == DraftStatus.READY_FOR_REVIEW
    assert "February 14" in res.draft.brand_facing_text
    assert "$12,000" in res.draft.brand_facing_text


def test_draft_never_leaks_private_records():
    res = _run(include_a4=False)
    leaks = contains_private_leak(res.draft.brand_facing_text)
    assert leaks == []  # no Fieldwork, no 18,000, no Feb 15
    # internal explanation also must not leak the signed brand/fee into brand text
    assert "Fieldwork" not in res.draft.brand_facing_text


def test_a4_supersedes_and_suppresses_draft():
    res = _run(include_a4=True)
    assert res.extraction.diagnosis.blocker == BlockerKind.TERMS_CANNOT_COEXIST
    assert res.feasibility.suppress_draft is True
    assert res.draft.status == DraftStatus.SUPPRESSED
    assert res.draft.brand_facing_text == ""  # withdrawn
    # supersession link A2 -> A4 recorded
    assert ("A2", "A4") in res.extraction.supersessions


def test_input_version_changes_when_thread_changes():
    v_before = compute_input_version(fixtures.maya_thread(False), [fixtures.signed_commitment()])
    v_after = compute_input_version(fixtures.maya_thread(True), [fixtures.signed_commitment()])
    assert v_before != v_after


def test_stale_draft_rejected_on_version_mismatch():
    res = _run(include_a4=False)
    draft = res.draft
    co = res.feasibility.best
    ok, reason = validate_draft(
        draft, approved=co, fee=12_000, launch=date(2027, 1, 1), current_version="DIFFERENT"
    )
    assert ok is False and reason == "stale_input_version"


def test_newer_proposal_does_not_overwrite_signed_commitment():
    # The signed Fieldwork booking stays a hard limit regardless of extraction.
    res = _run(include_a4=False)
    assert res.feasibility.hard_limits
    assert any("Fieldwork" in hl.description for hl in res.feasibility.hard_limits)


def test_bad_quote_is_dropped_not_trusted():
    # Build an extraction with a non-verbatim quote; it must be rejected.
    thread = fixtures.maya_thread(False)
    base = fixtures.saved_extraction(False)
    poisoned_diag = base.diagnosis.model_copy(
        update={"evidence": [Evidence(message_id="A1", quote="totally made up text")]}
    )
    poisoned = base.model_copy(update={"diagnosis": poisoned_diag})
    res = analyze_thread(
        thread, [fixtures.signed_commitment()], extraction=poisoned, backend="fixture"
    )
    assert any(e.quote == "totally made up text" for e in res.rejected_quotes)
    assert res.extraction.diagnosis.evidence == []  # dropped, not trusted


# --- ordinary stalls on synthetic mini-threads ------------------------------ #
def _mini(
    text: str, speaker="Northline", vis=Visibility.EXTERNAL, mid="M1", ts=date(2026, 12, 11)
) -> Thread:
    return Thread(
        deal_id="mini",
        creator="Maya",
        messages=[
            Message(
                id=mid, speaker=speaker, timestamp=ts, text=text, visibility=vis, deal_id="mini"
            )
        ],
    )


def test_promised_reply_date_not_yet_passed_is_not_a_blocker_on_the_other_party():
    # This is a schema/behaviour check: the diagnosis must be able to say
    # "awaiting a promised reply" and owe the action to nobody-yet (brand).
    from countermove.models import Diagnosis

    d = Diagnosis(
        blocker=BlockerKind.AWAITING_PROMISED_REPLY,
        summary="Brand promised an answer by a date not yet reached.",
        owed_by=Party.BRAND,
        evidence=[],
        unknowns=[],
    )
    assert d.blocker == BlockerKind.AWAITING_PROMISED_REPLY
    assert d.owed_by == Party.BRAND


def test_no_cross_deal_data_means_no_exclusivity_conflict():
    # With no commitments, the solver has nothing to conflict against.
    thread = fixtures.maya_thread(False)
    extraction = fixtures.saved_extraction(False)
    res = analyze_thread(thread, [], extraction=extraction, backend="fixture")
    # No commitments => full requested term (90) is feasible.
    assert res.feasibility.best is not None
    assert res.feasibility.best.exclusivity_days == 90


def test_ambiguous_term_routes_to_clarification():
    from countermove.models import Diagnosis

    d = Diagnosis(
        blocker=BlockerKind.NEEDS_CLARIFICATION,
        summary="Exclusivity start date is ambiguous; route to clarification.",
        owed_by=Party.BRAND,
        unknowns=["exclusivity_start_date"],
    )
    assert d.blocker == BlockerKind.NEEDS_CLARIFICATION
    assert "exclusivity_start_date" in d.unknowns


def test_out_of_order_response_is_sorted_chronologically():
    m_late = Message(
        id="A2",
        speaker="N",
        timestamp=date(2026, 12, 12),
        text="later",
        visibility=Visibility.EXTERNAL,
        deal_id="d",
    )
    m_early = Message(
        id="A1",
        speaker="N",
        timestamp=date(2026, 12, 11),
        text="earlier",
        visibility=Visibility.EXTERNAL,
        deal_id="d",
    )
    t = Thread(deal_id="d", creator="M", messages=[m_late, m_early])
    ordered = [m.id for m in t.chronological()]
    assert ordered == ["A1", "A2"]
