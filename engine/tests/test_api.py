"""End-to-end ASGI checks against an isolated SQLite queue and offline providers."""

import json

import pytest
from fastapi.testclient import TestClient

from countermove import backends, db, fixtures
from countermove.api import app
from countermove.backends import LiveBackend

DEAL = "/api/deal/" + fixtures.DEAL_ID
SOLVE = DEAL + "/solve"
LIVE = DEAL + "/live"
APPROVAL = {"approved": True, "provider": "openai"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("COUNTERMOVE_LOCAL_LLM", raising=False)
    monkeypatch.setenv("COUNTERMOVE_DB", str(tmp_path / "queue.sqlite3"))
    for provider in ("OPENAI", "ANTHROPIC"):
        monkeypatch.delenv(provider + "_API_KEY", raising=False)
        monkeypatch.delenv(provider + "_BASE_URL", raising=False)
    # Even if the developer has a paid key, no test may issue an actual request.
    monkeypatch.setattr(LiveBackend, "_call_llm", lambda *_: pytest.fail("unexpected request"))
    with TestClient(app) as session:
        yield session


@pytest.fixture
def configured(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "placeholder-for-tests")
    monkeypatch.setattr(backends, "find_spec", lambda _: True)
    return client


def get_json(response):
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def check_sources(body):
    messages = {m["id"]: m["text"] for m in body["thread"]}
    assert body["draft"]["input_version"] == body["input_version"]
    assert body["rejected_quotes"] == 0
    for record in [*body["terms"], body["diagnosis"]]:
        for citation in record["evidence"]:
            assert citation["quote"] in messages[citation["message_id"]]
    for limit in body["feasibility"]["hard_limits"]:
        source = limit["source"]
        assert source["quote"] in messages[source["message_id"]]


def test_queue_and_each_case_on_repeated_startup(client):
    deals = get_json(client.get("/api/queue"))["deals"]
    db.init_db()
    assert get_json(client.get("/api/queue"))["deals"] == deals
    assert [d["rank"] for d in deals] == [1, 2, 3, 4, 5]
    expected = {
        "Northline": ("exclusivity_conflict", "manager"),
        "Atlas": ("missing_brief", "brand"),
        "Ember": ("unanswered_question", "manager"),
        "Lumen": ("missing_approval", "brand"),
        "Forma": ("awaiting_promised_reply", "brand"),
    }
    assert {d["brand"] for d in deals} == expected.keys()
    for deal in deals:
        url = "/api/deal/" + deal["deal_id"]
        body = get_json(client.get(url))
        assert body["deal_id"] == deal["deal_id"]
        assert body["step"] == deal["current"]
        assert len(deal["steps"]) >= deal["current"]
        assert body["is_live"] is False and body["backend"] == "fixture"
        diagnosis = body["diagnosis"]
        assert (diagnosis["blocker"], diagnosis["owed_by"]) == expected[deal["brand"]]
        assert diagnosis["owed_by"] == deal["next_owner"]
        check_sources(body)
        if deal["brand"] == "Northline":
            assert body["signed_booking"]["launch"] == "2027-02-15"
            continue
        assert body["action"]
        assert body["signed_booking"] is None
        if deal["brand"] == "Forma":
            assert body["draft"]["brand_facing_text"] == ""
        for step in (1, 2):
            earlier = get_json(client.post(url + "/solve", json={"step": step}))
            assert earlier["thread"] == body["thread"][:step]
            assert earlier["action"] is None
            check_sources(earlier)


def test_history_has_no_future_evidence_and_invalidates_late_replies(client):
    states = [get_json(client.post(SOLVE, json={"step": i})) for i in range(1, 5)]
    assert len({s["input_version"] for s in states}) == 4
    assert [s["draft"]["status"] for s in states] == [
        "suppressed",
        "ready_for_review",
        "ready_for_review",
        "suppressed",
    ]
    for step, state in enumerate(states, 1):
        assert state["step"] == step
        assert [m["id"] for m in state["thread"]] == ["B1", "A1", "A2", "A3", "A4"][: step + 1]
        check_sources(state)
    assert states[2] == get_json(client.get(DEAL))
    assert states[3] == get_json(client.get(DEAL + "?with_a4=true"))
    assert states[3]["supersessions"] == [["A2", "A4"]]
    assert states[3]["draft"]["brand_facing_text"] == ""
    assert states[1] == get_json(client.post(SOLVE, json={"step": 2}))


@pytest.mark.parametrize(
    ("date", "days"),
    [
        ("2027-01-30", None),
        ("2027-01-31", 30),
        ("2027-02-10", 40),
        ("2027-04-01", 90),
    ],
)
def test_moved_booking_updates_evidence_without_mutating_the_source(client, date, days):
    body = get_json(client.post(SOLVE, json={"signed_launch": date}))
    check_sources(body)
    assert body["signed_booking"]["launch"] == date
    assert "February 15" not in body["thread"][0]["text"]
    f = body["feasibility"]
    if days is None:
        assert not f["feasible_days"] and f["best"] is None
        assert f["suppress_draft"] and not body["draft"]["brand_facing_text"]
    else:
        assert f["best"]["exclusivity_days"] == days
        assert f["best"]["first_free_day"] == date
        assert f["feasible_days"] == list(range(30, days + 1))
        assert body["diagnosis"]["blocker"] == (
            "no_conflict" if days == 90 else "exclusivity_conflict"
        )
    assert get_json(client.get(DEAL))["feasibility"]["best"]["exclusivity_days"] == 45


def test_selected_duration_keeps_the_optimum_and_refreshes_the_draft(client):
    first = get_json(client.get(DEAL))
    changed = get_json(client.post(SOLVE, json={"selected_days": 37}))
    f = changed["feasibility"]
    assert f["best"] == first["feasibility"]["best"]
    assert f["selected"]["exclusivity_days"] == 37
    assert f["selected"]["exclusivity_end_inclusive"] == "2027-02-06"
    assert first["input_version"] != changed["input_version"]
    reply = changed["draft"]["brand_facing_text"]
    assert "37 days" in reply and "$12,000" in reply
    for secret in ["Fieldwork", "18,000", "February 15", "other shoe"]:
        assert secret not in reply
    assert get_json(client.get(DEAL)) == first


@pytest.mark.parametrize(
    "params",
    [
        {"selected_days": 29},
        {"selected_days": 46},
        {"selected_days": "40"},
        {"step": 4, "selected_days": 45},
        {"step": 0},
        {"step": True},
        {"step": 1, "with_a4": True},
        {"step": 5},
        {"fee": 100},
        {"signed_launch": "2027-02-29"},
        {"signed_launch": "2127-02-15"},
    ],
)
def test_invalid_scenarios_return_validation_errors(client, params):
    assert client.post(SOLVE, json=params).status_code == 422


def test_deal_scope(client):
    assert client.get("/api/deal/unknown").status_code == 404
    assert client.post("/api/deal/unknown/solve", json={}).status_code == 404
    atlas = "/api/deal/atlas-story-2027/solve"
    for params in [{"step": 4}, {"selected_days": 40}, {"signed_launch": "2027-01-10"}]:
        assert client.post(atlas, json=params).status_code == 422


def test_origin_headers_and_size_limit(configured):
    for origin in ("https://different.invalid", "null", "http://testserver:5173"):
        assert configured.post(LIVE, json=APPROVAL, headers={"Origin": origin}).status_code == 403
    assert configured.post(LIVE, data=APPROVAL).status_code == 403
    assert configured.post(SOLVE, json={"ignored": "x" * 100001}).status_code == 413
    assert configured.get("/api/queue", headers={"Host": "other.invalid"}).status_code == 400
    allowed = configured.post(SOLVE, json={}, headers={"Origin": "http://testserver"})
    assert allowed.status_code == 200
    assert allowed.headers["x-frame-options"] == "DENY"


def test_offline_availability_and_no_automatic_requests(client, monkeypatch):
    assert get_json(client.get("/api/health"))["live_llm_configured"] is False
    assert client.post(LIVE, json=APPROVAL).status_code == 503
    monkeypatch.setenv("OPENAI_API_KEY", "placeholder-for-tests")
    monkeypatch.setattr(backends, "find_spec", lambda _: True)
    health = client.get("/api/health")
    assert get_json(health)["provider"] == "openai"
    assert "placeholder-for-tests" not in health.text
    assert get_json(client.get(DEAL))["is_live"] is False
    assert get_json(client.post(SOLVE, json={}))["is_live"] is False
    assert client.post(LIVE, json={**APPROVAL, "provider": "anthropic"}).status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {"provider": "openai"},
        {"approved": True},
        {**APPROVAL, "approved": False},
        {**APPROVAL, "approved": 1},
        {**APPROVAL, "approved": 1.0},
        {**APPROVAL, "approved": "yes"},
        {**APPROVAL, "selected_days": 40},
        {**APPROVAL, "api_key": "invalid"},
        *[
            {**APPROVAL, "messages": edits}
            for edits in [
                {"B1": "Hidden"},
                {"A3": "Private"},
                {"A4": "Future"},
                {"A1": " "},
                {"A1": "x" * 4001},
            ]
        ],
    ],
)
def test_live_requires_explicit_consent_and_valid_editable_messages(configured, body):
    assert configured.post(LIVE, json=body).status_code == 422


def test_approved_live_request_is_scoped_and_not_cached(configured, monkeypatch):
    calls = []
    edit = "We can consider at least 30 days. Same fee and launch date."

    def mock_provider(self, prompt):
        calls.append(json.loads(prompt))
        thread, _ = fixtures.snapshot(fixtures.DEAL_ID, step=2)
        data = fixtures.replay(thread).model_dump(mode="json")
        data["terms"][-1]["evidence"][-1]["quote"] = "at least 30 days"
        data["diagnosis"] = {
            "blocker": "no_conflict",
            "summary": "Check exclusivity.",
            "owed_by": "manager",
            "evidence": [{"message_id": "A2", "quote": "at least 30 days"}],
        }
        return json.dumps(data)

    monkeypatch.setattr(LiveBackend, "_call_llm", mock_provider)
    result = get_json(configured.post(LIVE, json={**APPROVAL, "messages": {"A2": edit}}))
    assert result["backend"] == "live" and result["is_live"] is True
    assert result["diagnosis"]["blocker"] == "exclusivity_conflict"
    assert result["feasibility"]["best"]["exclusivity_days"] == 45
    check_sources(result)
    assert len(calls) == 1
    assert [m["id"] for m in calls[0]["messages"]] == ["A1", "A2"]
    assert calls[0]["messages"][1]["text"] == edit
    original = get_json(configured.get(DEAL))
    assert original["thread"][2]["text"] == fixtures.A2.text
    assert original["input_version"] != result["input_version"]
    assert len(calls) == 1


@pytest.mark.parametrize("invalid", [False, True])
def test_provider_failures_never_echo_secrets_or_fallback(configured, monkeypatch, invalid):
    def mock_provider(self, prompt):
        if invalid:
            return "placeholder-for-tests"
        raise TimeoutError("placeholder-for-tests")

    monkeypatch.setattr(LiveBackend, "_call_llm", mock_provider)
    response = configured.post(LIVE, json=APPROVAL)
    assert response.status_code == 502
    assert "placeholder-for-tests" not in response.text
    assert "draft" not in response.json()


EXAMPLE = dict(
    brand="Oriel",
    creator="Iris Chen",
    as_of="2026-12-17",
    turns=[
        dict(
            speaker="brand",
            text="We can offer $8,500 for one Reel on 2027-03-01. "
            "We need 60 days of skincare exclusivity starting on launch. We can accept at least 21 days.",
        )
    ],
    booking=dict(
        brand="Petal", category="skincare", launch="2027-04-08", fee=9000, exclusivity_days=0
    ),
)


@pytest.mark.parametrize(
    ("booking", "days"),
    [
        ({}, 38),
        ({"category": "Footwear"}, 60),
        ({"launch": "2027-03-22"}, 21),
        ({"launch": "2027-03-21"}, None),
        ({"launch": "2027-02-01", "exclusivity_days": 29}, None),
        ({"launch": "2027-02-01", "exclusivity_days": 28}, 60),
    ],
)
def test_custom_rules_use_new_data_and_match_both_directions(configured, booking, days):
    data = {**EXAMPLE, "booking": {**EXAMPLE["booking"], **booking}}
    result = get_json(configured.post("/api/analyze", json=data))
    assert not result["is_live"] and result["backend"] == "rules"
    check_sources(result)
    f = result["feasibility"]
    assert (f["best"] and f["best"]["exclusivity_days"]) == days
    assert result["draft"]["status"] == ("ready_for_review" if days else "suppressed")
    text = result["draft"]["brand_facing_text"]
    assert "Petal" not in text and "9,000" not in text
    assert len(get_json(configured.get("/api/queue"))["deals"]) == 5


@pytest.mark.parametrize(
    "params",
    [
        {"consent": {"approved": "yes", "provider": "openai"}},
        {"consent": {"approved": 1, "provider": "openai"}},
        {"turns": []},
        {"turns": [{"speaker": "internal", "text": "Private"}]},
        {"turns": [{"speaker": "brand", "text": "  "}]},
        {"brand": "Manager"},
        {"creator": ""},
        {"booking": {**EXAMPLE["booking"], "exclusivity_days": -1}},
        {"as_of": "2026-02-29"},
    ],
)
def test_custom_validates_before_any_provider_call(configured, params):
    assert configured.post("/api/analyze", json={**EXAMPLE, **params}).status_code == 422


def test_custom_live_shares_only_external_content(configured, monkeypatch):
    def provider(self, prompt):
        assert all(t not in prompt for t in ["Iris", "Petal", "9000", "2027-04-08"])
        assert len(json.loads(prompt)["messages"]) == 1
        return json.dumps(
            dict(
                deal_id="synthetic",
                diagnosis=dict(
                    blocker="missing_brief",
                    owed_by="brand",
                    summary="Request the brief.",
                    evidence=[dict(message_id="M01", quote="The brief is missing.")],
                ),
            )
        )

    monkeypatch.setattr(LiveBackend, "_call_llm", provider)
    result = get_json(
        configured.post(
            "/api/analyze",
            json={
                **EXAMPLE,
                "turns": [dict(speaker="brand", text="The brief is missing.")],
                "consent": APPROVAL,
            },
        )
    )
    assert result["is_live"]
    assert result["draft"]["status"] == "ready_for_review"
    check_sources(result)


def test_reply_window_and_approval_version(client):
    url = "/api/deal/forma-spring/solve"
    base = get_json(client.post(url, json={}))
    due = get_json(client.post(url, json={"review_date": "2026-12-21"}))
    late = get_json(client.post(url, json={"review_date": "2026-12-22"}))
    assert due["diagnosis"]["blocker"] == "awaiting_promised_reply"
    assert not due["draft"]["brand_facing_text"]
    assert late["diagnosis"]["blocker"] == "overdue_reply"
    assert late["draft"]["brand_facing_text"] and late["action"] == "Request a decision update"
    assert len({d["input_version"] for d in (base, due, late)}) == 3
    for d in (base, due, late):
        check_sources(d)
    assert client.post(url, json={"review_date": "2026-12-16"}).status_code == 422
    assert client.post(url, json={"review_date": "2026-12-22", "step": 2}).status_code == 422
    assert client.post(SOLVE, json={"review_date": "2026-12-22"}).status_code == 422
