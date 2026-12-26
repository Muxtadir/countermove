import hashlib

from fastapi.testclient import TestClient

from countermove import study
from countermove.api import app


def test_isolation(tmp_path, monkeypatch):
    monkeypatch.delenv("STUDY_DATABASE_URL", raising=False)
    monkeypatch.setenv("STUDY_TEST_DB", str(tmp_path / "study.db"))
    monkeypatch.setenv("COUNTERMOVE_DB", str(tmp_path / "cases.db"))
    monkeypatch.setattr(
        study,
        "DIGESTS",
        {hashlib.sha256(k.encode()).hexdigest(): k for k in ("P01", "P02", "admin", "TEST")},
    )

    def auth(k):
        return {"Authorization": "Bearer " + k}

    url = "/api/study"
    data = {
        "position": 1,
        "conflict": "yes",
        "days": 32,
        "seconds": 6.2,
        "confidence": 4,
        "ease": 3,
        "feedback": "",
    }
    with TestClient(app) as c:
        assert c.get(url).status_code == 403
        for k in ["TEST", "P01"]:
            assert c.post(url, headers=auth(k), json=data).status_code == 200
            assert c.post(url, headers=auth(k), json=data).status_code == 409
        assert c.post(url, headers=auth("admin"), json=data).status_code == 403
        assert c.post(url, headers=auth("P02"), json={**data, "position": 2}).status_code == 409
    with TestClient(app) as c:
        assert c.get(url, headers=auth("P02")).json() == {"pid": "P02", "count": 0}
        r = c.get(url, headers=auth("admin")).json()
        assert len(r["rows"]) == len(r["test"]) == 1
        assert r["rows"][0]["correct"] == 1
