"""The optional on-device provider and promised reply boundaries, with no network."""

from datetime import date

import httpx
import pytest

from countermove import fixtures, local_model
from countermove.backends import BackendError, LiveBackend
from countermove.inference import analyze_thread
from countermove.intake import Intake
from countermove.timing import promised_reply


@pytest.fixture(autouse=True)
def local(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    monkeypatch.setenv("COUNTERMOVE_LOCAL_LLM", "llama2")


def one(text, speaker="brand"):
    return Intake(
        brand="Acme", creator="Test", as_of="2026-12-17", turns=[{"speaker": speaker, "text": text}]
    ).snapshot()[0]


def test_private_data_stays_out(monkeypatch):
    def classify(messages):
        assert messages == [{"sender": "brand", "text": m.text} for m in (fixtures.A1, fixtures.A2)]
        return "exclusivity"

    monkeypatch.setattr(local_model, "classify", classify)
    t, b = fixtures.snapshot(fixtures.DEAL_ID)
    result = analyze_thread(t, b, extraction=LiveBackend().extract(t), is_live=True, backend="live")
    assert result.feasibility.best.exclusivity_days == 45
    assert not result.rejected_quotes


@pytest.mark.parametrize(
    "text,label,expected",
    [
        ("The budget is unclear.", "approval", "needs_clarification"),
        ("Could we add a Story at this price?", "budget", "unanswered_question"),
        ("We don't have a final scope to share yet.", "unknown", "missing_brief"),
        (
            "We don't have a final scope to share yet. Everything is now signed.",
            "unknown",
            "needs_clarification",
        ),
        ("We need 7 days of exclusivity.", "exclusivity", "needs_clarification"),
        ("No decision.", "unknown", "needs_clarification"),
    ],
)
def test_local_grounding(monkeypatch, text, label, expected):
    monkeypatch.setattr(local_model, "classify", lambda _: label)
    assert LiveBackend().extract(one(text)).diagnosis.blocker == expected


@pytest.mark.parametrize(
    "change",
    [
        {"done": False},
        {"model": "other"},
        {"done_reason": "length"},
        {"message": {"content": "not json"}},
        {"message": {"content": '{"issue":"budget"}'}},
    ],
)
def test_local_protocol_fails_closed(monkeypatch, change):
    original = httpx.Client

    def fake(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False

        def reply(req):
            assert str(req.url) == local_model.URL
            body = {
                "model": local_model.MODEL,
                "done": True,
                "done_reason": "stop",
                "message": {"content": '{"issue":"brief"}'},
            }
            return httpx.Response(200, json=body | change)

        return original(transport=httpx.MockTransport(reply), **kwargs)

    monkeypatch.setattr(httpx, "Client", fake)
    with pytest.raises(BackendError):
        LiveBackend().extract(one("The brief is missing."))


@pytest.mark.parametrize(
    "text",
    [
        "We will reply by tomorrow.",
        "We will reply by 2027-02-29.",
        "If you agree, we will reply by 2027-02-28.",
        "We will reply by 2027-02-28. Never mind.",
        "We will reply by 9999-12-31.",
    ],
)
def test_ambiguous_or_invalid_deadline(text):
    assert promised_reply(one(text)) is None


def test_brand_only_and_leap_boundary():
    msg = "I’ll reply by Feb. 29, 2028."
    assert promised_reply(one(msg, "manager")) is None
    d, timing = promised_reply(one(msg), date(2028, 3, 1))
    assert d.blocker == "overdue_reply" and timing["follow_up"] == date(2028, 3, 1)
    assert d.evidence[0].quote == msg
