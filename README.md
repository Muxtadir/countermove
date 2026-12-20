# Countermove

**OVO Hack 48 · Rescue the stalled deal**

A talent manager can trace a stalled negotiation to the original messages, check a proposed term against signed bookings and review a counteroffer. The app has no send, accept or sign action. Use synthetic data only.

[Demo script](docs/DEMO.md) · [Architecture](docs/ARCHITECTURE.md) · [AI disclosure](docs/AI_USAGE.md) · [Deployment](docs/DEPLOYMENT.md)

**[Open Countermove](https://countermove-muxtadir.onrender.com/)** · [API health](https://countermove-muxtadir.onrender.com/api/health)

No login or setup. Use only fictional data. This free Render preview can take about a minute to wake after an idle period. Open Northline, select **Try Groq AI**, check the external messages, then approve the analysis. **Reset** returns to the interactive demo. Choose **Try Your Own Deal** to enter a fictional negotiation. The application has no email integration and does not persist visitor deals.

React and FastAPI share one HTTPS origin. The server verifies evidence, computes all feasible dates and constructs the commercial terms. Groq returns structured facts and proposed wording after explicit approval. The signed booking stays out of the model request. The browser can copy a reviewed draft and cannot send it.

## Run locally

Use Python 3.11 or newer, Node 22.12+ and npm. From the project root on macOS or Linux, run the following once. The live extra installs both model clients. No API key is needed to run the demo.

```sh
python3 -m venv engine/.venv
engine/.venv/bin/python -m pip install -e 'engine[api,dev,live]'
npm --prefix web ci
npm --prefix web run build
```

Start the server after building the web app.

```sh
cd engine
.venv/bin/python -m uvicorn countermove.api:app --host 127.0.0.1 --port 8765 --no-access-log
```

Open [Countermove](http://127.0.0.1:8765/). FastAPI serves both the React build and the API. Stop with Ctrl+C. For development, run `npm --prefix web run dev` from the root in another terminal and use [Vite](http://127.0.0.1:5174/). Keep the API on 8765. The SQLite demo queue seeds automatically. The default database path is relative to the server working directory.

## Explore this build

**Start Guided Demo** walks through Northline in seven steps. It combines fictional messages, a clearly labeled recording of a real Groq extraction and the live deterministic solver. It uses no model quota. The public timing table below documents the original deployment.

- **Overview** separates proposed fees and signed commitments. Invoice amounts and budget ceilings do not count toward either total.
- **Deal Inbox** starts on five priority cases. **All deals** shows all nine. Press `/` to search by creator, brand, sector or problem. **Campaigns** filters by sector and **Creators** groups deals by person.
- **Deal X-ray** highlights the source. Open **Conflict map** and pick a brand to see its evidence. **Compare alternatives** checks the closest and shortest permitted terms. Only the active demo can adopt an alternate duration for review.
- **Negotiation Lab** recalculates a hypothetical calendar, total fee and fee per deliverable. It uses Northline as an example when the current thread lacks a complete exclusivity offer. Experiments never authorize a draft.
- **Activity History** lists recent decisions and approvals for this tab. Switch deals to discard custom input. Refresh to clear session history.

## Try the rescue

1. Open **Northline** and select the underlined minimum to highlight the source. Expand **Why 45 days?** to check the boundary.
2. Open **Review draft**. The linked brand, its fee and Maya’s private note stay out of the reply. Checking approval enables local copying only.
3. Choose **Test scenario**. A February 10 booking yields 40 days. January 31 leaves exactly 30. January 30 leaves 29 and withdraws the draft. Select **Reset demo**.
4. Choose **Replay** and select the legal update. Mandatory 90 days replaces earlier flexibility. No offer survives. Reset to the current thread.
5. Try Atlas for a missing brief or Forma for a reply that is still on time. **Try Your Own Deal** accepts editable fictional messages and an optional signed booking. The sample yields 38 days. Switching deals or reloading discards this input.

6. Select **Try Groq AI** and review the messages. Approve one analysis. The banner shows live or cached status, the actual model and the server-to-Groq round trip. Select **Reset** to return to the demo. **Synthetic demo → View offline Groq example** replays a recorded Maya result without contacting a model.

### Analyze a fresh thread

Choose **Try Your Own Deal** and edit the sample, or clear the fields. Use **Paste email or thread** for a single email or start each message on a new line with `Brand:` or `Manager:`. Select **Use conversation** and review the senders. Add an optional signed booking with a matching category. Select **Use Groq for this analysis** and approve only the fictional external messages you intend to share. Use **Edit thread** to add a follow-up and recheck the terms. Local rules remain available without a network inference.

The composer supports tone presets and editable greetings and closings using a limited vocabulary. The commercial paragraph stays locked. Every edit clears approval. Nothing is sent.

## Analysis options

| Mode | How it works |
| --- | --- |
| Synthetic demo | Hand-annotated extractions for nine fictional threads. The dates, feasible range and replies are computed locally. |
| Local rules | New analysis reads explicit offer sentences like the editable example, simple questions and common missing-information statements. Unsupported phrasing goes to review. |
| Groq | Live strict JSON on the server, validated facts and AI wording, bounded by the local solver. Cache hits show the original time. A separate recorded example remains available offline. |
| Saved Codex CLI | The manager runs one terminal command using ChatGPT. The app rechecks the saved facts and shows the original model, time, latency and permitted alternatives. |
| On-device Llama 2 | Optional Ollama classifier with constrained labels, a local reader and explicit per-request approval. |
| Live SDK extraction | Optional OpenAI or Anthropic request for structured terms and quotes. Provider usage may incur charges. |

**Offline judging** works without credentials or a personal cache. Use a clean checkout and leave the root configuration absent or choose `AI_PROVIDER=offline`. Try Forma on Dec 21 and Dec 22 to see the transition from waiting to a review-only follow-up.

### Groq configuration

Use the API extra from the local setup above. Copy [.env.example](.env.example) to the project-root `.env` only when it does not already exist. Set `AI_PROVIDER=groq` and add `GROQ_API_KEY` privately on the server. Keep `GROQ_BASE_URL=https://api.groq.com/openai/v1` and `GROQ_MODEL=openai/gpt-oss-120b`. Optionally set `GROQ_FALLBACK_MODEL=openai/gpt-oss-20b` for temporary service failures. Both models use Groq. Restart the server. `GET /api/health` checks configuration without consuming inference quota. Production disables the other providers and the personal cache.

### Personal ChatGPT mode

If needed install the [official Codex CLI](https://developers.openai.com/codex/cli/) with `npm install -g @openai/codex`. Run `codex login` and choose ChatGPT in the official browser flow. Check `codex login status`. Set `AI_PROVIDER=codex_cli`, `CODEX_ENABLED=true`, `CODEX_MODEL=auto` and `CODEX_TIMEOUT=120` in the root `.env`. Restart the API. From the root, approve one synthetic example.

```sh
engine/.venv/bin/python -m countermove.codex_cli maya --approve
```

This shares the fictional creator name and external thread with OpenAI under your subscription. No API key is required. Repeating unchanged inputs reuses the validated result. Refresh Northline and select **Saved Codex**. The browser cannot invoke Codex. See [CLI controls and supported scenarios](docs/CODEX.md).

### Other optional providers

For on-device classification, install the llama2 model in Ollama, set `AI_PROVIDER=ollama` and `COUNTERMOVE_LOCAL_LLM=llama2`, then run `OLLAMA_HOST=127.0.0.1:11465 OLLAMA_NO_CLOUD=1 ollama serve` before starting Countermove. The classifier handles up to 3,000 bytes of serialized conversation. To deliberately run nine synthetic development checks against this service use `engine/.venv/bin/python -m countermove.evaluate`. These examples informed development and measure the combined pipeline.

For optional paid SDK use, select `AI_PROVIDER=openai_api` or `AI_PROVIDER=anthropic` and configure only the matching server-side key. The original key-based detection remains available when AI_PROVIDER is unset. Explicit offline and Codex selections disable all browser model calls. Never put keys in Vite or source control. See [.env.example](.env.example). Restart the API, open **Synthetic demo** or **Try Your Own Deal**, review external messages and approve one request. Invalid provider output leaves the previous view intact. Use synthetic data only.

## Verify

From the root with the server running and Google Chrome installed, run the following. Provider tests use simulated transports. Browser tests intercept provider calls and use an isolated clipboard.

```sh
engine/.venv/bin/python -m pytest -q engine/tests
engine/.venv/bin/countermove-bench
engine/.venv/bin/ruff check engine/countermove engine/tests
npm --prefix web run check
npm --prefix web test
engine/.venv/bin/python -m pip wheel --no-deps --wheel-dir engine/dist ./engine
```

The Python wheel packages the engine. Use the editable checkout and built web directory for the complete app.

### Real Groq smoke test

With the local server running, explicitly approve transmission of the synthetic examples. The tests check actual provider metadata, fees, dates and draft provenance. A recorded demonstration cannot pass as live. A cache hit reuses an earlier response and is labeled. The Chrome check requires the normal browser test dependencies.

```sh
engine/.venv/bin/python -m countermove.verify_groq --approve
node web/demo/verify-live.mjs http://127.0.0.1:8765/ --approve
node web/demo/verify-thread.mjs --approve
```

## Local workspace verification

A Chrome run on December 20 used Groq `openai/gpt-oss-120b` and observed HTTP 200 on Northline (861 ms, 45 days), a new $7,350 skincare thread (1,104 ms, 34 days) and its mandatory 60-day follow-up (988 ms, no draft). A different $9,600 skincare thread used for the live screenshot yielded 37 days in 908 ms. These are single observations. Browser regression tests run separately without external inference.

## Public verification

These measurements cover the original Render release before the portfolio update.

The deployed React app and FastAPI server share [one HTTPS origin](https://countermove-muxtadir.onrender.com/). The backend serves routes under `/api`. An anonymous production check used Groq `openai/gpt-oss-120b` with HTTP 200 for each scenario below. Times are individual server-to-provider round trips measured on December 20, 2026 UTC. They exclude the page load and cold start.

| Synthetic negotiation | Verified decision | Time |
| --- | --- | ---: |
| Northline | 45 days at $12,000 with the signed February 15 booking protected | 919 ms |
| Updated legal requirement | No feasible offer at 90 mandatory days. Draft withdrawn | 1,014 ms |
| New food campaign | 32 days at $9,400, with a 21-day lower bound and May 7 booking | 948 ms |

Repeating the original Northline review was a cache hit. Submitting an immediate duplicate of the new conversation returned HTTP 429 with Retry-After. Unrelated origins were rejected. No organizer inputs were used.

With Chrome installed and the web dependencies ready, run `node web/demo/verify-public.mjs` from the repository root to check mobile browser traffic, rejected input and recovery on the deployed site without consuming Groq quota.

## Hosting and security

Use the [Render blueprint](render.yaml) with the [deployment guide](docs/DEPLOYMENT.md). The Docker image builds Vite in a separate stage and runs a single unprivileged FastAPI worker on the assigned port. React calls relative API routes. The free preview can sleep after 15 minutes idle. The local rate limits and cache reset on process restart. The SQLite inbox is reproducible from bundled synthetic fixtures. All important demo inputs and the recorded example ship in the repository.

## Scope and submission status

This is a single-manager hackathon prototype with a production frontend build. It has no multi-user authentication, durable approvals, inbox sync or external delivery. Review category scope and every proposal manually. The official [starter kit resources](https://ovo-hack-48.devpost.com/resources) did not expose a verified download during the audit. Arena mapping, accuracy and starter-data validation remain pending. No official answers or score were generated.

[Architecture and audit](docs/ARCHITECTURE.md) · [AI use and reuse](docs/AI_USAGE.md) · [Demo script](docs/DEMO.md) · [Judging review](docs/JUDGING.md) · [Arena readiness](docs/ARENA.md)
