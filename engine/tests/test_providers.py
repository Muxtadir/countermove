"""Offline checks. Exercise both SDKs through in-memory transports."""

import importlib
import json

import pytest

from countermove import backends, fixtures
from countermove.backends import (
    BackendError,
    BackendUnavailable,
    FixtureBackend,
    LiveBackend,
    detect_provider,
    get_backend,
)
from countermove.inference import analyze_thread
from countermove.models import Visibility


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    monkeypatch.delenv("COUNTERMOVE_LOCAL_LLM", raising=False)
    for name in ("OPENAI", "ANTHROPIC"):
        for suffix in ("API_KEY", "MODEL", "BASE_URL", "AUTH_TOKEN"):
            monkeypatch.delenv(f"{name}_{suffix}", raising=False)


def test_explicit_live_request_does_not_fall_back(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "    ")
    assert detect_provider() is None
    assert isinstance(get_backend(), FixtureBackend)
    with pytest.raises(BackendUnavailable):
        get_backend(prefer_live=True)


def test_missing_sdk_disables_live(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unused")
    monkeypatch.setattr(backends, "find_spec", lambda _: None)
    assert detect_provider() is None


@pytest.mark.parametrize("name", ["OPENAI", "ANTHROPIC"])
def test_api_key_never_follows_custom_endpoint(monkeypatch, name):
    monkeypatch.setenv(name + "_API_KEY", "unused")
    monkeypatch.setenv(name + "_BASE_URL", "https://api.openai.com@untrusted.invalid/v1")
    assert detect_provider() is None
    with pytest.raises(BackendUnavailable):
        LiveBackend()


def external_extraction():
    return {
        "deal_id": fixtures.DEAL_ID,
        "diagnosis": {
            "blocker": "no_conflict",
            "summary": "Check the exclusivity range.",
            "owed_by": "manager",
            "evidence": [{"message_id": "A2", "quote": "at least 30 days"}],
        },
    }


@pytest.fixture
def offline_backend(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unused")
    monkeypatch.setattr(backends, "find_spec", lambda _: True)
    return LiveBackend()


@pytest.mark.parametrize(
    "raw",
    [
        "not JSON",
        json.dumps({**external_extraction(), "extra": "bad"}),
        json.dumps({**external_extraction(), "deal_id": "another-brand"}),
        json.dumps({**external_extraction(), "supersessions": [["B1", "A1"]]}),
        json.dumps(
            {
                **external_extraction(),
                "terms": [{"kind": "fee", "state": "proposed", "value": 12000}],
            }
        ),
    ],
)
def test_reject_malformed_or_out_of_scope_results(offline_backend, monkeypatch, raw):
    monkeypatch.setattr(offline_backend, "_call_llm", lambda _: raw)
    with pytest.raises(BackendError):
        offline_backend.extract(fixtures.maya_thread())


def test_cannot_cite_undisclosed_note(offline_backend, monkeypatch):
    data = external_extraction()
    data["diagnosis"]["evidence"] = [
        {"message_id": "A3", "quote": "Please keep that deal private."}
    ]
    monkeypatch.setattr(offline_backend, "_call_llm", lambda _: json.dumps(data))
    with pytest.raises(BackendError, match="outside this thread"):
        offline_backend.extract(fixtures.maya_thread())


def test_empty_external_view_does_not_contact_provider(offline_backend, monkeypatch):
    thread = fixtures.maya_thread()
    thread.messages = [fixtures.A3, fixtures.B1]
    monkeypatch.setattr(offline_backend, "_call_llm", lambda _: pytest.fail("unexpected call"))
    with pytest.raises(BackendError, match="No external messages"):
        offline_backend.extract(thread)


def test_local_solver_cross_checks_external_terms(offline_backend, monkeypatch):
    thread, commitments = fixtures.snapshot(fixtures.DEAL_ID, step=2)
    data = external_extraction()
    data["terms"] = fixtures.replay(thread).model_dump(mode="json")["terms"]
    monkeypatch.setattr(offline_backend, "_call_llm", lambda _: json.dumps(data))
    extraction = offline_backend.extract(thread)
    result = analyze_thread(
        thread, commitments, extraction=extraction, backend="live", is_live=True
    )
    assert result.feasibility.best.exclusivity_days == 45
    assert result.draft.brand_facing_text
    assert "Fieldwork" not in result.draft.brand_facing_text


def install_mock_transport(monkeypatch, provider, handler):
    """Inject a mock into the HTTPX version used by the installed SDK."""
    sdk = pytest.importorskip(provider)
    client = sdk.DefaultHttpxClient
    http = importlib.import_module(client.__base__.__module__.split(".")[0])
    monkeypatch.setattr(
        sdk,
        "DefaultHttpxClient",
        lambda **kwargs: client(transport=http.MockTransport(handler), **kwargs),
    )
    monkeypatch.setenv(provider.upper() + "_API_KEY", "synthetic-test-only")
    monkeypatch.setenv(provider.upper() + "_MODEL", "test-model")
    return http


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_wire_format_and_disclosure_boundary(monkeypatch, provider):
    requests = []
    extraction = json.dumps(external_extraction())

    def handler(request):
        requests.append(request)
        if provider == "openai":
            return http.Response(
                200,
                json={
                    "id": "mock",
                    "object": "chat.completion",
                    "created": 1,
                    "model": "test-model",
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": extraction},
                        }
                    ],
                },
            )
        return http.Response(
            200,
            json={
                "id": "mock",
                "type": "message",
                "model": "test-model",
                "role": "assistant",
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
                "content": [{"type": "text", "text": extraction}],
            },
        )

    http = install_mock_transport(monkeypatch, provider, handler)
    thread = fixtures.maya_thread()
    thread.messages.append(
        fixtures.B1.model_copy(
            update={
                "id": "other",
                "text": "Other external negotiation",
                "visibility": Visibility.EXTERNAL,
            }
        )
    )
    result = get_backend(prefer_live=True).extract(thread)
    assert result.diagnosis.evidence[0].quote == "at least 30 days"
    assert len(requests) == 1
    req = requests[0]
    assert req.extensions["timeout"]["read"] == 30
    payload = json.loads(req.content)
    assert payload["model"] == "test-model"
    if provider == "openai":
        assert str(req.url) == "https://api.openai.com/v1/chat/completions"
        assert req.headers["Authorization"] == "Bearer synthetic-test-only"
        assert payload["store"] is False
        system = payload["messages"][0]["content"]
    else:
        assert str(req.url) == "https://api.anthropic.com/v1/messages"
        assert (
            req.headers.get("x-api-key") == "synthetic-test-only"
            or req.headers.get("authorization") == "Bearer synthetic-test-only"
        )
        system = payload["system"]
    assert "JSON Schema" in system
    body = payload["messages"][-1]
    assert body["role"] == "user"
    assert [m["id"] for m in json.loads(body["content"])["messages"]] == ["A1", "A2"]
    for private in ["Fieldwork", "Maya", "other shoe", "Other external", "synthetic-test-only"]:
        assert private not in req.content.decode()


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
@pytest.mark.parametrize("status", [307, 429, 500])
def test_no_redirects_retries_or_error_detail_leaks(monkeypatch, provider, status):
    requests = []

    def handler(request):
        requests.append(request)
        return http.Response(
            status,
            headers={"location": "https://untrusted.invalid/"},
            json={"error": {"message": "synthetic-test-only"}},
        )

    http = install_mock_transport(monkeypatch, provider, handler)
    with pytest.raises(BackendError) as exc:
        LiveBackend().extract(fixtures.maya_thread())
    assert len(requests) == 1
    assert "synthetic-test-only" not in str(exc.value)
