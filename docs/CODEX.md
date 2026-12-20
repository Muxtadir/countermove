# Personal Codex CLI reviews

The terminal starts an approved analysis. Inference uses OpenAI through your ChatGPT login, consumes subscription capacity and requires a network connection. The dashboard only opens a saved reading. No API key, account sharing, background worker or hosted proxy is required.

## Setup

Use the editable installation in the [README](../README.md) on macOS or Linux. Install the [official CLI](https://developers.openai.com/codex/cli/) if needed. If the CLI is already available, keep it.

```sh
npm install -g @openai/codex
codex --version
codex exec --help
codex login status
```

If signed out, run `codex login`, choose **Sign in with ChatGPT** and complete the official browser flow. Verify that status says **Logged in using ChatGPT**. Do not paste tokens or copy credential files. API-key sign-in is rejected. The tested CLI was 0.179.0-alpha.5.1. Versions lacking the required controls can fail closed. See [non-interactive execution](https://developers.openai.com/codex/noninteractive/) for structured outputs.

Set these values in the project-root `.env`. Environment variables take precedence. Restart the web server after changing settings.

```dotenv
AI_PROVIDER=codex_cli
CODEX_ENABLED=true
CODEX_MODEL=auto
CODEX_TIMEOUT=120
```

The auto setting omits the model argument and uses the authenticated CLI default with personal config disabled. An explicit model must be available on your account. The timeout covers the inference command, from 1 to 600 seconds. A separate login check allows 15 seconds.

## Review one example

Run from the project root. The approval flag authorizes sharing the synthetic creator name and the focal external messages with OpenAI once on a cache miss. To check for an existing result only, omit the flag.

```sh
engine/.venv/bin/python -m countermove.codex_cli maya --approve
```

Open [the dashboard](http://127.0.0.1:8765/), refresh and choose **Northline → Saved Codex**. If the dashboard was already open, use **Synthetic demo → Load saved review**. Review the timestamp, CLI model, original wall time, evidence, options, conflict and suggested reply. **Reset** returns to the annotated demo. A legal update or booking change is a different input. A saved review cannot be applied to an edited conversation.

| CLI argument | Dashboard selection |
| --- | --- |
| maya | Northline at the current message |
| legal | Northline → Replay → Legal update |
| atlas | Atlas |
| ember | Ember |
| lumen | Lumen |
| forma | Forma on its original review date |

Only these built-in synthetic snapshots are accepted. Each new approved run can consume capacity. The manual command has no mail access or arbitrary prompt argument. Custom messages use the separate offline reader or an explicitly selected browser provider. A private signed record is never included in Codex input. The model cannot check that record. The local solver does.

## Trust boundary

- The CLI module alone imports the process runner. It checks ChatGPT authentication, uses an argument list, an isolated temporary working directory and stdin, and passes a minimal environment without API keys. It requests ephemeral read-only execution with no approvals, shell, web search, plugins, hooks, apps, images or subagents. It ignores personal CLI config and supplies no MCP servers. Machine and organization policies still apply. Ephemeral sessions do not guarantee deletion of service-side records.
- Only strict structured JSON passes. The reader checks parties, dates, literal evidence, allowed labels and whole-message contractual wording. A legal replacement must match the previous duration. Incomplete or conflicting offers cannot authorize a counter. Local calendar checks and a fixed fee apply before the reply is assembled. The model chooses a professional opening and strategy codes. Local templates supply a verified salutation and the permitted terms. Arbitrary model prose cannot enter the reply.
- The private, ignored `.countermove/` directory contains a process lock and atomically written files keyed by contract version, configured model, source messages, visibility and commitments. Records include synthetic source quotes, model, original UTC finish time and measured execution time. Cache reads validate the schema and run the solver again. No login check or model call occurs on a cache hit. A model change or input change selects a different cache entry. Auto mode retains the original model until that entry is removed. A local user with filesystem write access can modify metadata. The cache is not a signed audit log.
- The web route only reads fixed snapshot IDs. No route launches a process. Historical and simulated drafts are preview-only. The app requires separate human approval for copying. No message is sent.

## Troubleshooting

For a missing CLI or sign-in, check installation and the login status above. For a usage limit, wait for the account reset or stay in the offline demo. For a timeout, check connectivity before changing the limit. For model unavailability use auto. For a rejected cache, move the matching file out of the private cache before manually approving another attempt. Invalid responses, process failures and concurrent requests produce no new result. There are no automatic application retries or paid fallbacks.

For judges, keep `AI_PROVIDER=offline` and `CODEX_ENABLED=false`, use a clean checkout without the personal cache, and follow **Try the rescue** in the README. The public starter data and Arena schema are independent of this workflow.
