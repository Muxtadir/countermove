# Local implementation inventory

Paths below cover the personal Codex integration, on-device and follow-up improvements, and private demo work. They exclude dependencies, compiled caches, test outputs and previously existing source that was only inspected.

| Area | Paths |
| --- | --- |
| Configuration | `.env.example`, `.gitignore`, private ignored `.env`, ignored `.countermove/` review cache |
| Engine | `engine/pyproject.toml`, `engine/countermove/{api,backends,codex_cli,saved,reader,local_model,evaluate,timing,models,inference,draft,intake}.py` |
| Dashboard | `web/src/{App.tsx,api.ts,types.ts,styles.css}`, `web/src/components/{Diagnosis,NewAnalysis,Workspace}.tsx` |
| Verification | `engine/tests/{conftest,test_api,test_providers,test_codex,test_local_model}.py`, `web/tests/workspace.spec.ts` |
| Walkthrough | `web/demo/{capture.mjs,chapters.json,voice.py,render.py}`, `docs/Countermove.mp4` |
| Documentation | `README.md`, `docs/{CODEX,AI_USAGE,ARCHITECTURE,ARENA,DEMO,JUDGING,CHANGES}.md` |
| Local builds | `web/dist/`, `engine/dist/countermove-0.1.0-py3-none-any.whl` |


## Groq and hosting

The Groq provider and its opt-in verifier are in `engine/countermove/groq.py` and `verify_groq.py`. The recorded synthetic example is `maya_groq.json`. API and provider selection, consent, solver versioning, draft rendering and React state were extended in place. See `engine/tests/test_groq.py`, `web/tests/workspace.spec.ts` and `web/demo/verify-live.mjs` for verification. Hosting and publication controls are in `Dockerfile`, `.dockerignore`, `render.yaml` and `scripts/check_secrets.py`.
