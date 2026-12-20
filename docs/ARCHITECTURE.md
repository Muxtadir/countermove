# Architecture and takeover audit

## What Kiro left

The project contained a Python package, FastAPI, SQLite queue metadata, Pydantic records, two provider clients, the Maya fixture, React components, Vite config and tests. The original 155-line styles.css was present through its responsive section. All 22 existing tests passed and the original web build succeeded after installing dependencies. There was no Git repository in the project directory.

| Area | Observed gap | Change |
| --- | --- | --- |
| Queue and API | Atlas was listed but returned 404. The API always used Maya’s saved facts. | Five working cases, historical snapshots, custom intake and explicit live routes |
| Evidence | Dropping a quote could leave its value in the solver. Missing facts could default to zero or 1970. | Validate citations, values, visibility, update order and booking evidence before solving |
| Feasibility | The original check only looked forward. Moving the booking left its source unchanged. | Check both directions, recompute the source and retain every feasible duration |
| Reply | Fixed copy and a fixture-specific token list could miss changes. | Public field templates, exact reconstruction, version checks and approval before app-assisted copy |
| UI | Hardcoded dates, one toggle, stale-response races and no copy feedback | Calendar-day chart, replay, exact highlighting, request cancellation and an approval dialog |
| Evaluation | The old benchmark read expected labels during prediction and could mislabel a heuristic as a model. | Independent assertions on the actual solver and draft path. Arena stays separate. |

## Data flow

```text
React workspace → same-origin FastAPI → snapshot or synthetic intake
                                   → saved annotations / local reader / approved model
                                   → typed extraction and evidence validation
                                   → active terms + private signed records
                                   → feasibility bounds → review draft or hold
                                   → versioned response → manager review → local copy
```

- **Storage.** SQLite contains queue metadata and a fixed demonstration order. The API seeds missing rows without replacing existing rows. Synthetic source records live in fixtures.py. New analysis accepts up to ten ordered turns on one conversation date and one optional linked booking. The booking text renders the supplied structured fields. The app does not persist custom threads or draft approvals.
- **History.** Messages sort by calendar date and ID. Replay includes only the selected prefix and the prior signed record. The fourth Northline turn is a hypothetical legal change. A replacement must be later and concern the same kind of term. A proposed change cannot demote a confirmed term.
- **Grounding.** Providers see the focal external messages. Codex also receives the fictional creator name. A quote must match after whitespace normalization. Amounts, dates, category scope, duration and start language get additional checks. Internal notes can corroborate a fact but cannot supply public commercial terms alone. A matching excerpt cannot prove the interpretation of all surrounding language.
- **Optimization.** A term of N days occupies [launch, launch + N). Match creator and category after case and whitespace normalization. An earlier signed window covering launch makes the proposal impossible. Each future applicable post caps N at the number of days to that post. Intersect all caps with the authorized range. The largest remaining integer minimizes the change to the request. Fee and launch stay fixed. The engine accepts multiple commitments. The current UI supplies one. Runtime is linear in the bookings plus the number of returned days.
- **Example.** January 1 through February 14 spans 45 days. Day 46 is February 15, a signed post. A 30-day floor leaves 16 choices. Requiring 90 days leaves none.
- **Review.** Unknown required terms or impossible windows suppress offers. Some ordinary blockers permit a narrowly worded question. A promised reply can remain on hold. The client invalidates approval on changes and ignores obsolete responses. Historical and moved-booking previews cannot use the copy button. This is a UI review control, not an authorization service.
- **Boundaries.** The server binds locally, validates hosts and POST origins, limits request size and disables API caching. Credentials remain server-side. Do not expose it to a network without authentication, tenant isolation, rate controls, audit storage and a data retention policy. The API has no access path to execute the CLI or send mail.

## Routes

| Method and path | Purpose |
| --- | --- |
| GET /api/health | Local provider configuration without a network probe |
| GET /api/queue | Original five priority cases and replay steps. Add `?portfolio=true` for all nine and value classifications |
| POST /api/simulate | Validated hypothetical offer, scope and optional booking. Returns the calendar boundary, number of choices and average unit fee. No persistence, draft or provider |
| GET /api/demo/groq | Recheck a recorded synthetic Groq reading against the original signed booking |
| GET /api/deal/{id} | Current saved snapshot |
| POST /api/deal/{id}/solve | Optional step, signed_launch, review_date and selected_days |
| POST /api/deal/{id}/live | Explicit approved boolean, provider and optional external edits |
| POST /api/analyze | Temporary synthetic thread, optional booking and optional provider consent |
| GET /api/deal/{id}/saved?step=N | Read a matching local Codex review and recheck its evidence and constraints |
| GET /api/kit/status | Verified integration status |

Whole-dollar USD, explicit English or ISO dates, exact normalized categories and launch-based daily windows define the supported negotiation model. Category synonyms, territory, exceptions, budgets spanning currencies and overlapping rights need manager interpretation. The fixed demo clock does not monitor a real inbox.


## Manual and on-device inference

The [Codex command](../engine/countermove/codex_cli.py) is a separate process entry point, outside FastAPI. The [saved review contract](../engine/countermove/saved.py) contains typed schemas, exact evidence checks, approved strategy codes and comparison with independently parsed offer terms. A cache miss needs explicit terminal approval. The API reads an existing review only for a known deal and step, verifies the current input hash and recomputes feasibility. The greeting, selected opening and verified offer body are bound to the draft version. The normal dashboard opens in fixture mode and never automatically requests inference. See [Codex controls](CODEX.md).

The optional on-device classifier sends only external roles and message bodies to a fixed loopback endpoint. Labels are constrained by signals in the final turn. A direct question, explicit status or dated promise can resolve ambiguity through the same rules as the offline reader. An unverified exclusivity change stops the counter. Llama 2 cannot supply a number or a quotation for the solver.

An explicit brand promise at the end of the latest message is compared with the review date in calendar days. The due day is inclusive. The next day permits a check-in for review. This is a simulation without scheduled activity. A changed date invalidates prior approvals. Relative deadlines, conditional promises and later messages need human review.

## Hosted preview

A single Render service serves compiled React assets and the API. In production the app accepts only the configured host, requires the matching HTTPS origin for POSTs, disables API documentation and personal Codex reads and restricts inference to Groq. The external conversation is untrusted. No tools or completion passthrough are provided. Python validates the strict response, checks the term sources and renders the selected proposal inside a restricted question generated by Groq. See [deployment boundaries](DEPLOYMENT.md).

`GET /api/demo/groq` replays a genuine synthetic Northline extraction and rechecks the booking. The recorded result, process-cache hits and fresh inference have distinct provenance. On failure the unedited Northline example can fall back to the recording, with visible feedback. Custom messages require a separate local-rules action. There is no background model request.


## Workspace review

| Perspective | Friction in the previous preview | Current interaction |
| --- | --- | --- |
| CEO | The opportunity and signed exposure were hard to compare | Separate portfolio totals and a map identify the exact booking at risk. Proposals stay separate from invoices and signed fees. |
| Operations | Sources sat to the right of the decision and approval was easy to miss | The center conversation and right-side recommendation share a selection. The reply editor retains checked terms, clears approval after edits and never sends. |
| AI engineering | The default demonstration obscured the boundary between model and solver | Recorded, cached and live results are labeled. Source navigation, replay and a provider-free sandbox make the decision reproducible. |

The queue remains a fixed synthetic snapshot. The activity list holds at most 100 entries in React memory, with no custom message text. The Lab cancels obsolete requests. Its scope and fee calculations are descriptive only. Original thread evidence is authoritative for copyable proposals. Input checks reject common instruction overrides before provider calls, but arbitrary natural language is untrusted. Server-side source checks, the restricted response schema and the absence of sending tools remain essential.
