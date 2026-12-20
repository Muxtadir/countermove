# AI use and code reuse

Kiro Crew generated the initial Countermove implementation, including the Python models, Maya and Northline example, early solver and draft logic, provider adapters, API, SQLite queue, tests and React workspace. Codex continued from that code, audited it, revised the engine and interface, added cases, offline parsing, provider safeguards and approval controls, and produced tests and documentation. The project owner supplied the track, objective and constraints. This disclosure makes no claim that a human wrote the generated code or reviewed every line.

In the optional paid SDK modes a manager may authorize OpenAI or Anthropic to extract typed facts, identify a blocker and cite the original conversation. The provider receives the focal deal ID and external message IDs, speaker labels, dates and text. Internal records, linked bookings and the separate creator field stay local. Anything typed into external messages can reach the provider. Use fictional examples only.

The model has no tools for sending, updating a booking or signing. Python validates evidence, checks feasibility and composes a limited reply. A manager decides whether to copy it. Neither the annotated demo nor the local grammar calls a model. The SDK integration tests exercised simulated HTTP responses. No paid SDK call was made.

The project uses React, TypeScript, Vite, Inter via Fontsource, Lucide, FastAPI, Uvicorn, SQLite, Pydantic, python-dotenv, OpenAI and Anthropic SDKs, pytest, HTTPX, Playwright, Ruff and Prettier. Dependency manifests and the web lockfile identify the packages. The demonstration records are synthetic. No organizer code, Arena labels or competitor answers were imported.


## Development and private demo

- Codex was used both as the coding assistant and as a manually invoked ChatGPT-authenticated CLI provider. A single approved run used the CLI default reported as `gpt-6.3-astra` on December 20, 2026 at 01:22:42 UTC. The measured wall time for `codex exec` was 7.742 seconds, excluding login verification. Subsequent matching requests used the cache. This is one observation, with no claim about typical latency.
- The CLI received Maya Ortiz's fictional name and the external Northline messages A1 and A2. It extracted the fee, deliverable, launch, category, 90-day request, 30-day floor, owner, evidence and potential overlap. It selected a shortening strategy and a controlled opening. Only the local solver knew the private booking, computed the 45-day cap and built the verified offer. The legal update used deterministic replay and a simulated CLI response in tests. No second subscription inference was run.
- Ollama served the existing local Llama 2 model for development. The first pass matched six of nine known cases. After adding question and promise rules the pipeline matched eight. Extending the offline grammar for an explicit missing scope brought the combined result to nine. The same examples informed the changes. This measures development behavior of the hybrid path and supplies no independent estimate of classifier accuracy.
- Playwright captured the running app at each decision. The private walkthrough uses those still frames, editorial highlights, a scripted macOS Samantha voice and timed English captions encoded with FFmpeg via imageio-ffmpeg. The final sequence reopens the saved Codex result. No live call is made for video playback or during the recording script.

The project has no official Arena score. No private correspondence or authentication material belongs in an entry. Keep the local cache, credentials and generated test outputs private.

## Groq

Groq hosts the open-weight model `openai/gpt-oss-120b` for the online demo. The server sends only external synthetic message IDs, speaker labels, dates and text. The model returns strict structured data, source references, a diagnosis and constrained counteroffer wording. Python verifies quotations, finds support for dates and commercial terms and checks the private calendar. Python inserts the validated proposal into the AI wording. The model never chooses the final financial or calendar boundaries. A solver rejection suppresses the draft. Read [Groq's data controls](https://console.groq.com/docs/your-data) before use.

Actual local requests covered Maya, a superseding legal restriction and a previously unseen train campaign. The live browser check measured one 902 ms response for Maya. The recorded example in `maya_groq.json` came from a separate real 1,016 ms response. These are individual observations. Some generated responses failed the evidence or wording gate during development. Invalid output never counts as a successful analysis. Simulated provider failures in tests are separate from the opt-in live checks. Codex also implemented and tested the hosting configuration. The [public verification results](../README.md#public-verification) report distinct production requests. The optional fallback model is restricted to `openai/gpt-oss-20b` through Groq.

## Local workspace revision

Codex extended the existing interface and FastAPI service with portfolio views, additional fictional negotiations, a simulation route, linked evidence, guided replay, constrained editing and regression checks. OpenAI image generation supplied nine fictional portrait tiles in a locally bundled image. The brand marks are original SVG artwork. No creator photographs or private messages were used.

The tour reuses the labeled Groq recording. Replay, date changes, alternative durations, dashboard totals and the Lab run without new model requests. The simulator uses the same calendar solver as review and does not infer willingness to accept a change in scope, price or timing. Tone controls use local text presets. Live requests and measured times for the [updated local build](../README.md#local-workspace-verification) are separate from the hosted preview.
