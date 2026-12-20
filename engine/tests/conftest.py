"""Personal provider settings and cached results cannot influence test runs."""

import pytest


@pytest.fixture(autouse=True)
def isolated_review(monkeypatch, tmp_path):
    for name in ("GROQ_API_KEY", "GROQ_BASE_URL", "GROQ_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.delenv("CODEX_MODEL", raising=False)
    monkeypatch.delenv("CODEX_ENABLED", raising=False)
    monkeypatch.delenv("CODEX_TIMEOUT", raising=False)
    monkeypatch.setenv("COUNTERMOVE_CACHE", str(tmp_path / "reviews"))
