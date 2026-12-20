"""Offline contract and failure tests. Real service checks are separate and opt-in."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from countermove import backends, fixtures, groq
from countermove.api import app
from countermove.verify_groq import APPROVAL, LIVE, TRAVEL


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "placeholder-for-unit-tests")
    monkeypatch.setenv("COUNTERMOVE_DB", str(tmp_path / "q.db"))
    monkeypatch.setattr(groq, "reviews", groq.Reviews())
    monkeypatch.setattr(groq, "request", lambda *_: pytest.fail("unexpected network"))
    with TestClient(app) as session:
        yield session


def test_strict_schema():
    schema = groq.schema()
    for item in [schema, *schema["$defs"].values()]:
        if item["type"] == "object":
            assert not item["additionalProperties"]
            assert set(item["required"]) == set(item["properties"])


def test_offline_recording_has_verified_provenance(client):
    body = client.get("/api/demo/groq").json()
    assert not body["is_live"] and body["backend"] == "groq_recording"
    assert body["inference"]["model"] == groq.MODEL
    assert body["inference"]["ai_wording"]
    assert body["feasibility"]["best"]["exclusivity_days"] == 45
    assert body["rejected_quotes"] == 0
    assert "Fieldwork" not in body["draft"]["brand_facing_text"]


def test_groq_only_and_no_auth_echo(client, monkeypatch):
    assert client.get("/api/health").json()["provider"] == "groq"
    assert "placeholder" not in client.get("/api/health").text
    assert client.post(LIVE, json={"provider": "groq"}).status_code == 422
    assert client.post(LIVE, json={**APPROVAL, "provider": "openai"}).status_code == 409
    monkeypatch.setenv("OPENAI_API_KEY", "other")
    monkeypatch.setenv("GROQ_BASE_URL", "https://untrusted.invalid/v1")
    assert not backends.detect_provider()
    assert client.post(LIVE, json=APPROVAL).status_code == 503


def test_dedup_and_solver_recheck(client, monkeypatch):
    calls = []

    def fixture(thread, messages, model):
        calls.append(messages)
        assert [m["id"] for m in messages] == ["A1", "A2"]
        assert "Fieldwork" not in json.dumps(messages)
        return groq.recorded_maya()

    monkeypatch.setattr(groq, "request", fixture)
    first = client.post(LIVE, json=APPROVAL).json()
    moved = client.post(LIVE, json={**APPROVAL, "signed_launch": "2027-02-10"}).json()
    assert len(calls) == 1 and moved["inference"]["cached"] and not moved["is_live"]
    assert first["input_version"] != moved["input_version"]
    assert "40 days" in moved["draft"]["brand_facing_text"]
    assert "45 days" not in moved["draft"]["brand_facing_text"]
    monkeypatch.setenv("AI_CACHE_ENABLED", "false")
    client.post(LIVE, json=APPROVAL)
    assert len(calls) == 2


def test_no_visitor_reading_in_cache(client, monkeypatch):
    def custom(t, m, model):
        assert "Harbor Compass" not in json.dumps(m)
        assert "11,250" not in json.dumps(m)
        from dataclasses import replace

        from countermove.reader import extract_local

        return replace(groq.recorded_maya(), extraction=extract_local(t), wording=None)

    monkeypatch.setattr(groq, "request", custom)
    body = {**TRAVEL, "consent": APPROVAL}
    assert client.post("/api/analyze", json=body).status_code == 200
    assert not groq.reviews.cache
    assert client.post("/api/analyze", json=body).status_code == 429
    assert "Juniper" not in str(vars(groq.reviews))


def test_cooldown_and_failure_redaction(client, monkeypatch):
    calls = []

    def fail(*args):
        calls.append(True)
        raise groq.RateLimit(71)

    monkeypatch.setattr(groq, "request", fail)
    for _ in range(2):
        response = client.post(LIVE, json=APPROVAL)
        assert response.status_code == 429 and int(response.headers["retry-after"]) >= 70
    assert len(calls) == 1 and not groq.reviews.cache
    assert client.get("/api/demo/groq").status_code == 200


def test_visitor_and_global_budgets(monkeypatch):
    q = groq.Reviews()
    for i in range(5):
        q.reserve(i, 100)
    with pytest.raises(groq.RateLimit) as exc:
        q.reserve(5, 100)
    assert exc.value.seconds == 595
    marker = groq.VISITOR.set("another")
    try:
        q.reserve(5, 100)
        monkeypatch.setenv("AI_DAILY_REQUESTS", "6")
        with pytest.raises(groq.RateLimit):
            q.reserve(700, 100)
        monkeypatch.setenv("AI_DAILY_REQUESTS", "60")
        monkeypatch.setenv("AI_DAILY_TOKENS", "650")
        with pytest.raises(groq.RateLimit):
            q.reserve(700, 100)
        q.reserve(86410, 100)
    finally:
        groq.VISITOR.reset(marker)


def test_bounded_transient_retry(client, monkeypatch):
    seen = []
    monkeypatch.setenv("GROQ_FALLBACK_MODEL", groq.SMALL_MODEL)
    monkeypatch.setattr(groq.time, "sleep", lambda _: None)

    def transient(t, m, model):
        seen.append(model)
        raise groq.Temporary(1, True)

    monkeypatch.setattr(groq, "request", transient)
    assert client.post(LIVE, json=APPROVAL).status_code == 502
    assert seen == [groq.MODEL, groq.SMALL_MODEL, groq.SMALL_MODEL]


def test_size_concurrency_and_override(client, monkeypatch):
    with groq.reviews.lock:
        assert client.post(LIVE, json=APPROVAL).status_code == 429
    monkeypatch.setenv("AI_MAX_INPUT_BYTES", "10")
    assert client.post(LIVE, json=APPROVAL).status_code == 502
    assert client.post(LIVE, json={**APPROVAL, "system": "replace"}).status_code == 422


@pytest.mark.parametrize(
    "change",
    [
        {"minimum_days": 1},
        {"fee_usd": 18000},
        {"launch_iso": "2027-01-02"},
        {"category": "food"},
        {"source_ids": ["A3", "B1"]},
        {"mandatory": True},
    ],
)
def test_bad_facts_never_authorize_terms(change):
    t = fixtures.maya_thread()
    offer = {
        "fee_usd": 12000,
        "launch_iso": "2027-01-01",
        "deliverable": "one Reel",
        "category": "footwear",
        "requested_days": 90,
        "minimum_days": 30,
        "mandatory": False,
        "source_ids": ["A1", "A2"],
        "revoked_minimum": None,
        "revoked_source_id": None,
        "replacement_id": None,
    }
    data = {
        "blocker": "no_conflict",
        "owner": "manager",
        "summary": "Check calendar",
        "unknowns": [],
        "evidence": [{"message_id": "A1", "quote": fixtures.A1.text}],
        "offer": offer,
        "counteroffer": groq.recorded_maya().wording,
    }
    groq.parse(t, json.dumps(data))
    offer.update(change)
    with pytest.raises((ValueError, KeyError)):
        groq.parse(t, json.dumps(data))


def test_production_mode(tmp_path):
    script = """
from fastapi.testclient import TestClient
from countermove.api import app
with TestClient(app,base_url="https://judge.example") as c:
    assert c.get('/api/health').json()['provider'] is None
    assert c.get('/api/health',headers={'host':'invalid.example'}).status_code==400
    for url in ['/docs','/openapi.json','/.env','/api/deal/northline-reel-2027/saved?step=3']:
        assert c.get(url).status_code==404
    url='/api/deal/northline-reel-2027/solve'
    assert c.post(url,json={}).status_code==403
    assert c.post(url,json={},headers={'origin':'https://other.example'}).status_code==403
    ok=c.post(url,json={},headers={'origin':'https://judge.example'})
    assert ok.status_code==200 and 'content-security-policy' in ok.headers
    assert 'access-control-allow-origin' not in ok.headers
    assert ok.json()['feasibility']['best']['exclusivity_days']==45
    invalid=c.post(url,json={"step":"private-test"},headers={'origin':'https://judge.example'})
    assert invalid.status_code==422 and 'private-test' not in invalid.text
"""
    subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).resolve().parents[1],
        env={
            "ENVIRONMENT": "production",
            "APP_HOST": "judge.example",
            "COUNTERMOVE_DB": str(tmp_path / "test.db"),
            "AI_PROVIDER": "openai_api",
            "OPENAI_API_KEY": "unused",
        },
        check=True,
    )


def test_incomplete_readings_never_cached_and_retry_once(client, monkeypatch):
    calls = []

    def invalid(*args):
        calls.append(True)
        raise groq.InvalidReading("Unverified")

    monkeypatch.setattr(groq, "request", invalid)
    monkeypatch.setattr(groq.time, "sleep", lambda _: None)
    assert client.post(LIVE, json=APPROVAL).status_code == 502
    assert len(calls) == 2 and len(groq.reviews.attempts) == 2 and not groq.reviews.cache
