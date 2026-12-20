"""Quote-matching tests, including same-meaning rewrites and graceful unknowns."""

from datetime import date

from countermove.models import Evidence, Message, Thread, Visibility
from countermove.quotes import quote_appears, validate_evidence


def _thread() -> Thread:
    return Thread(
        deal_id="d",
        creator="Maya",
        messages=[
            Message(
                id="A1",
                speaker="Northline",
                timestamp=date(2026, 12, 11),
                text="We can do $12,000 for one Reel on January 1, 2027.",
                visibility=Visibility.EXTERNAL,
                deal_id="d",
            )
        ],
    )


def test_verbatim_quote_matches():
    assert validate_evidence(Evidence(message_id="A1", quote="We can do $12,000"), _thread())


def test_whitespace_is_normalised_but_wording_is_not():
    # Extra spaces/newlines still match (whitespace-only normalisation).
    assert quote_appears("We can do   $12,000", "We can do $12,000 for one Reel.")
    # A same-meaning rewrite must NOT match (graceful unknown, not a false positive).
    assert not quote_appears(
        "We are able to pay twelve thousand dollars", "We can do $12,000 for one Reel."
    )


def test_rewritten_email_same_meaning_marks_unknown():
    # The LLM returns a paraphrase; the verbatim gate rejects it -> fact dropped.
    bad = Evidence(message_id="A1", quote="We will pay 12k for a single Reel")
    assert validate_evidence(bad, _thread()) is False


def test_missing_message_id_rejected():
    assert validate_evidence(Evidence(message_id="ZZ", quote="anything"), _thread()) is False
