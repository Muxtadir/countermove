from fastapi.testclient import TestClient

from countermove.api import app


def test_local_route_and_trace(monkeypatch, tmp_path):
    monkeypatch.setenv("COUNTERMOVE_DB", str(tmp_path / "new.db"))
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    monkeypatch.setenv("COUNTERMOVE_LOCAL_LLM", "llama2")
    with TestClient(app) as client:
        r = client.post(
            "/api/analyze",
            json=dict(
                brand="Pine",
                creator="Test",
                as_of="2026-12-01",
                turns=[
                    dict(
                        speaker="brand",
                        text="We will pay $500 for one Reel on 2027-02-02. We need 20 days of fitness exclusivity from launch.",
                    )
                ],
                consent=dict(approved=True, provider="ollama"),
            ),
        )
        assert r.json()["backend"] == "rules" and not r.json()["is_live"]
        bad = client.post("/api/analyze", json={})
        assert bad.status_code == 422 and bad.headers["x-request-id"] != r.headers["x-request-id"]
        assert r.headers["server-timing"].startswith("app;dur=")
