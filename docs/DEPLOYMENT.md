# Free hackathon preview

The [Render free web service](https://render.com/docs/free) hosts both halves of Countermove. A single origin avoids cross-site requests and a second deployment. The app runs without a local tunnel. This configuration targets an event preview. Render recommends paid instances for long-term production workloads.

The active deployment is [Countermove](https://countermove-muxtadir.onrender.com/) with [server health](https://countermove-muxtadir.onrender.com/api/health). The service runs independently of the development machine. Use the existing Render dashboard for updates. Only use the creation steps below for a new installation.

## Create the service

1. Open the [Render Blueprint](https://dashboard.render.com/blueprint/new?repo=https://github.com/Muxtadir/countermove) or choose **New → Blueprint** in Render and select the public GitHub repository `Muxtadir/countermove`, branch `main`. The spec is `render.yaml` at the repository root. Use a free workspace without paid add-ons, payment methods or automatic billing.
2. Confirm a single **Free** Docker web service and no paid database, disk or other resource. In the secret field for `GROQ_API_KEY`, enter the value directly from your private server environment. It is declared with `sync: false`. Never enter it in chat, a Git URL, a client variable, a build command or a screenshot. No other credentials are needed. If prompted for billing, stop.
3. Render builds the root Dockerfile using an allowlisted context. The Node stage runs `npm ci` and `npm run build`. The Python stage installs `engine[api]` and runs Uvicorn on `0.0.0.0:$PORT`. The image declares no secret build arguments. Render supplies the assigned hostname and managed TLS. Automatic deploys are disabled. Use the dashboard to deploy reviewed updates manually.
4. Verify the actual assigned HTTPS URL, `/api/health`, refresh, first-party POSTs, cross-origin rejection and a visitor session without a login. Test **Try Groq AI**, **New analysis**, **Replay** and **Reset**. The browser smoke command in the README accepts the assigned Render URL. A green health check verifies configuration only.

## Controls

The [blueprint](../render.yaml) specifies all nonsecret values. Set `ENVIRONMENT=production`, `DEBUG=false`, `CODEX_ENABLED=false` and `AI_PROVIDER=groq`. The deployment expects `RENDER_EXTERNAL_HOSTNAME` or an explicit `APP_HOST` without scheme. Frontend requests use relative `/api` URLs. There is no wildcard CORS or general-purpose completion endpoint. Local-only Codex and paid SDK paths are disabled. The health endpoint does not contact Groq.

The [published Groq limits](https://console.groq.com/docs/rate-limits) listed 100 requests and 200,000 tokens per day for each GPT-OSS model at review. Actual account limits can differ. Check the Groq console before opening access. This project never provisions or upgrades a paid plan.

| Control | Default |
| --- | --- |
| AI_VISITOR_REQUESTS | 5 attempts per 10 minutes per hashed ingress address |
| AI_REQUESTS_PER_MINUTE | 8 across the worker |
| AI_DAILY_REQUESTS | 60 attempts per rolling day |
| AI_DAILY_TOKENS | 140,000 reserved units per rolling day using a conservative input byte estimate plus the completion cap |
| AI_MAX_INPUT_BYTES / AI_MAX_TOKENS | 6,000 serialized input bytes and 2,048 completion tokens |
| AI_TIMEOUT_SECONDS / AI_MAX_RETRIES | 30 seconds per HTTP operation, up to 2 retries for temporary failures. A rejected reading may be retried once within that limit. |
| AI_CACHE_ENABLED | True. Cache only canonical fixture readings for 15 minutes. Recompute the solver on private changes. |

One worker permits one in-flight inference. Short retry delays are honored, longer ones trigger a cooldown. A Groq 429 sets a cooldown without an automatic retry. Cached demos still work. On the next approved request after cooldown, live mode is available again. A visitor’s custom text and result are never stored in the application cache or database. Only a short-lived fingerprint is used to suppress duplicate custom submissions. Access logging is off. Platform and provider data policies still apply.

Rate limits and caches are in memory. Restarts clear them, so the provider's free account limits remain the final quota boundary. Shared networks can share one visitor allowance. SQLite stores seedable demo metadata only. No visitor account, upload, private mailbox, client secret or durable consent history is required. No artificial keep-alive is used. Render can sleep after 15 idle minutes and a cold start can take about a minute. Monthly free compute, bandwidth and build limits apply. Use only synthetic data.
