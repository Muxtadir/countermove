"""Local same-origin API. Offline replay is the default, including on page refresh."""

from __future__ import annotations

import hashlib
import ipaddress
import logging
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import db, fixtures, saved, study
from .adapters import kit_adapter
from .backends import BackendError, BackendUnavailable, FixtureBackend, LiveBackend, detect_provider
from .groq import MODEL, VISITOR, RateLimit, recorded_maya
from .inference import analyze_thread
from .intake import Consent, Intake
from .lab import Experiment
from .models import Commitment, Thread, Visibility
from .reader import extract_local
from .timing import promised_reply

ROOT = Path(__file__).resolve().parents[2]
if os.getenv("ENVIRONMENT") != "production":
    load_dotenv(ROOT / ".env", interpolate=False)
PRODUCTION = os.getenv("ENVIRONMENT") == "production"
HOST = os.getenv("RENDER_EXTERNAL_HOSTNAME") or os.getenv("APP_HOST")
if PRODUCTION and not HOST:
    raise RuntimeError("Configure the deployment hostname.")
SALT = secrets.token_bytes(32)


def visitor(request):
    address = request.client.host if request.client else "unknown"
    # The Render ingress appends the connecting address. Ignore arbitrary left-hand entries.
    if PRODUCTION and os.getenv("RENDER_EXTERNAL_HOSTNAME"):
        address = request.headers.get("x-forwarded-for", address).split(",")[-1].strip()
    try:
        ip = ipaddress.ip_address(address)
        address = (
            str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)
        )
    except ValueError:
        address = "unknown"
    return hashlib.blake2s(address.encode(), key=SALT).hexdigest()


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="Countermove",
    version="0.1.0",
    lifespan=lifespan,
    openapi_url=None if PRODUCTION else "/openapi.json",
    debug=False,
)
if PRODUCTION:

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse(
            {"detail": "Check the deal fields, message length and approval."}, status_code=422
        )


app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=[HOST] if PRODUCTION else ["localhost", "127.0.0.1", "testserver"],
)


@app.middleware("http")
async def same_origin(request: Request, call_next):
    VISITOR.set(visitor(request))
    if request.method == "POST":
        # Prevent cross-site form posts and requests from unrelated web pages.
        origin = request.headers.get("origin")
        valid = origin is None or origin == f"{request.url.scheme}://{request.headers['host']}"
        if PRODUCTION:
            valid = origin == f"https://{HOST}"
        if not valid or request.headers.get("content-type", "").split(";")[0] != "application/json":
            return JSONResponse({"detail": "Use the same-origin JSON API."}, status_code=403)
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > 100_000:
            return JSONResponse({"detail": "Request exceeds the local limit."}, status_code=413)
    try:
        response = await call_next(request)
    except Exception:
        if not PRODUCTION:
            raise
        response = JSONResponse(
            {"detail": "Analysis unavailable. Try the offline demo."}, status_code=500
        )
    if PRODUCTION:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; connect-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
        )
        response.headers["Strict-Transport-Security"] = "max-age=31536000"

    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.middleware("http")
async def measure(request: Request, call_next):
    trace = secrets.token_hex(12)
    start = time.perf_counter()
    response = await call_next(request)
    duration = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = trace
    response.headers["Server-Timing"] = f"app;dur={duration:.2f}"
    if request.url.path.startswith("/api/"):
        logging.getLogger("countermove").info(
            '{"id":"%s","status":%d,"ms":%.2f}', trace, response.status_code, duration
        )
    return response


class SolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review_date: date | None = None
    signed_launch: date | None = Field(None, ge=date(2026, 12, 1), le=date(2027, 12, 31))
    with_a4: StrictBool = False
    step: int | None = Field(None, ge=1, le=4, strict=True)
    selected_days: int | None = Field(None, ge=0, le=36600, strict=True)


class LiveRequest(SolveRequest, Consent):
    messages: dict[str, str] = Field(default_factory=dict, max_length=10)


def _edited(thread: Thread, edits: dict[str, str]) -> Thread:
    editable = {
        m.id
        for m in thread.messages
        if m.visibility == Visibility.EXTERNAL and m.deal_id == thread.deal_id
    }
    if not edits.keys() <= editable or any(not 1 <= len(t.strip()) <= 4000 for t in edits.values()):
        raise ValueError(
            "Only nonempty, external synthetic messages up to 4000 characters are allowed."
        )
    return thread.model_copy(
        update={
            "messages": [
                m.model_copy(update={"text": edits[m.id].strip()}) if m.id in edits else m
                for m in thread.messages
            ]
        }
    )


def _analyze(deal_id: str, req: SolveRequest) -> dict:
    if deal_id != fixtures.DEAL_ID and deal_id not in fixtures.CASES:
        raise HTTPException(404, "Deal not found.")
    try:
        if req.with_a4 and req.step not in (None, 4):
            raise ValueError("Conflicting replay steps.")
        thread, commitments = fixtures.snapshot(
            deal_id, signed_launch=req.signed_launch, with_a4=req.with_a4, step=req.step
        )
        if isinstance(req, LiveRequest):
            if req.selected_days is not None:
                raise ValueError("A live extraction requires a fresh solve.")
            thread = _edited(thread, req.messages)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return _run(
        thread,
        commitments,
        req if isinstance(req, LiveRequest) else None,
        req.selected_days,
        req.review_date,
    )


def _run(
    thread: Thread,
    commitments: list[Commitment],
    consent: Consent | None,
    selected_days: int | None = None,
    review_date: date | None = None,
    *,
    imported: saved.Saved | None = None,
    recorded: bool = False,
) -> dict:
    deal_id = thread.deal_id
    run = None
    try:
        if recorded:
            run = recorded_maya()
            extraction = run.extraction
            source = "groq_recording"
        elif imported:
            extraction = saved.verify(thread, imported.reading)
            source = "codex_cli"
        elif consent:
            backend = LiveBackend()
            if consent.provider != backend.provider:
                raise HTTPException(409, "The selected provider changed. Refresh before approving.")
            extraction = backend.extract(thread)
            run = backend.run
            source = "groq_cache" if run and run.cached else "live"
        elif deal_id == "synthetic":
            extraction = extract_local(thread)
            source = "rules"
        else:
            extraction = FixtureBackend().extract(thread)
            source = "fixture"
        promise = promised_reply(thread, review_date)
        timing = None
        if promise:
            diagnosis, timing = promise
            extraction = extraction.model_copy(update={"diagnosis": diagnosis})
        elif review_date:
            raise ValueError("No explicit reply deadline in the latest message.")
        result = analyze_thread(
            thread,
            commitments,
            extraction=extraction,
            is_live=source == "live",
            backend=source,
            selected_days=selected_days,
            review_date=review_date,
        )
    except RateLimit as exc:
        raise HTTPException(429, str(exc), headers={"Retry-After": str(exc.seconds)}) from None
    except BackendUnavailable as exc:
        raise HTTPException(503, str(exc)) from None
    except BackendError as exc:
        raise HTTPException(502, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(
            422, "Check the scenario, replay step and allowed duration." if consent else str(exc)
        ) from None

    case = fixtures.CASES.get(deal_id)
    step = sum(m.deal_id == deal_id for m in thread.messages)
    action = case.action if case and step == len(case.messages) and not result.is_live else None
    if result.is_live or source in ("rules", "codex_cli", "groq_cache"):
        action = {
            "missing_brief": "Request the brief before quoting",
            "missing_approval": "Check who can approve the proposal",
            "uncertain_budget": "Clarify the available budget",
            "awaiting_promised_reply": "Wait for the promised reply",
            "overdue_assets": "Check the outstanding assets and request a new delivery date",
            "unanswered_question": "Resolve the unanswered question before proceeding",
            "needs_clarification": "Confirm the unclear terms before drafting",
        }.get(result.extraction.diagnosis.blocker)
    scenario = saved.scenario_for(thread) if source == "fixture" and not PRODUCTION else None
    metadata = run.apply(result) if run else None
    if imported:
        saved.personalize(imported, result)
    return {
        **result.extraction.model_dump(mode="json"),
        "input_version": result.input_version,
        "is_live": result.is_live,
        "inference": metadata,
        "provider": "groq"
        if recorded
        else "codex_cli"
        if imported
        else consent.provider
        if consent
        else None,
        "scenario": scenario,
        "has_saved": bool(scenario and saved.available(thread, commitments)),
        "review": saved.details(imported, result) if imported else None,
        "backend": result.backend,
        "label": {
            "live": "Live extraction",
            "groq_cache": "Cached Groq extraction",
            "groq_recording": "Offline Groq example",
            "rules": "Local rules",
            "fixture": "Saved extraction",
            "codex_cli": "Saved Codex CLI review",
        }[source],
        "thread": thread.chronological(),
        "feasibility": result.feasibility,
        "draft": result.draft,
        "signed_booking": commitments[0] if commitments else None,
        "rejected_quotes": len(result.rejected_quotes),
        "step": step,
        "timing": timing,
        "action": (
            "Request a decision update"
            if result.extraction.diagnosis.blocker == "overdue_reply"
            else action
        ),
    }


@app.get("/api/health")
def health() -> dict:
    provider = detect_provider()
    return {
        "status": "ok",
        "live_llm_configured": bool(provider),
        "provider": provider,
        "model": MODEL if provider == "groq" else None,
    }


@app.get("/api/kit/status")
def kit_status() -> dict:
    return kit_adapter.kit_status()


@app.get("/api/demo/groq")
def demo_groq():
    thread, bookings = fixtures.snapshot(fixtures.DEAL_ID)
    return _run(thread, bookings, None, recorded=True)


@lru_cache(maxsize=32)
def _fixture_date(key: str):
    # Only static, shipped fixtures. No user content or edited versions.
    return fixtures.snapshot(key)[0].chronological()[-1].timestamp


@app.get("/api/queue")
def get_queue(portfolio: bool = False) -> dict:
    deals = []
    for row in db.queue():
        key = row["deal_id"]
        case = fixtures.CASES.get(key)
        if not case and key != fixtures.DEAL_ID:
            continue
        if row["rank"] > 5 and not portfolio:
            continue
        sector, amount, basis = fixtures.PORTFOLIO[key]
        deals.append(
            {
                **row,
                "sector": sector,
                "amount": amount,
                "basis": basis,
                "latest": _fixture_date(key),
                "signed": fixtures.signed_commitment() if key == fixtures.DEAL_ID else None,
                "campaign": case.campaign if case else "Instagram Reel",
                "headline": case.headline if case else "Exclusivity conflict",
                "steps": [m[0] for m in case.messages]
                if case
                else ["Initial offer", "Flexible terms", "Creator note", "Legal update"],
                "current": len(case.messages) if case else 3,
            }
        )
    return {"deals": deals}


@app.get("/api/deal/{deal_id}")
def get_deal(deal_id: str, with_a4: bool = False) -> dict:
    return _analyze(deal_id, SolveRequest(with_a4=with_a4))


@app.get("/api/deal/{deal_id}/saved")
def get_saved(deal_id: str, step: int) -> dict:
    """Load a known synthetic snapshot. There is no invocation or upload path."""
    if PRODUCTION or (deal_id, step) not in saved.SCENARIOS.values():
        raise HTTPException(404, "No saved review for this step.")
    thread, bookings = fixtures.snapshot(deal_id, step=step)
    try:
        cached = saved.read_saved(thread, bookings)
    except (ValueError, OSError):
        raise HTTPException(
            409, "The local review failed verification. Use the offline demo."
        ) from None
    if not cached:
        raise HTTPException(404, "No matching review yet. Run the local command, then load again.")
    return _run(thread, bookings, None, imported=cached[0])


@app.post("/api/deal/{deal_id}/solve")
def solve_deal(deal_id: str, req: SolveRequest) -> dict:
    return _analyze(deal_id, req)


@app.post("/api/deal/{deal_id}/live")
def analyze_live(deal_id: str, req: LiveRequest) -> dict:
    return _analyze(deal_id, req)


@app.post("/api/simulate")
def simulate(experiment: Experiment):
    try:
        return experiment.evaluate()
    except ValueError:
        raise HTTPException(422, "Check the dates and the minimum duration.") from None


@app.post("/api/analyze")
def analyze_synthetic(request: Intake) -> dict:
    thread, commitments = request.snapshot()
    # Local triage adds no numerical facts to a fully parsed offer.
    # Stay honest about provenance when no inference was needed.
    if (
        request.consent
        and request.consent.provider == "ollama"
        and detect_provider() == "ollama"
        and extract_local(thread).terms
    ):
        return _run(thread, commitments, None)
    return _run(thread, commitments, request.consent)


app.get("/api/study")(study.progress)
app.post("/api/study")(study.submit)


@app.get("/study")
def study_page():
    from fastapi.responses import FileResponse

    return FileResponse(ROOT / "web/dist/index.html", headers={"Cache-Control": "no-store"})


# Development can run without a frontend build. Production serves one origin.
dist = ROOT / "web" / "dist"
if (dist / "index.html").exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
