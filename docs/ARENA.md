# OVO Arena readiness

**Pending the organizer's kit.** Rechecked December 19, 2026 Pacific time. The public [resources page](https://ovo-hack-48.devpost.com/resources) describes a starter kit, but the page and [announcements](https://ovo-hack-48.devpost.com/updates) available during this audit had no download link or answer schema. No verified local copy was found. The application therefore has no official Arena results, score or submission file.

The [event page](https://ovo-hack-48.devpost.com/) requires agent-generated output at `arena/answers.json` using the kit README. Up to 10 project points depend on Arena accuracy and up to 5 on demonstrating the workflow with starter data. Both remain unverified. Recheck the [rules](https://ovo-hack-48.devpost.com/rules), which were still labeled draft at review.

## Inspect an unpacked release

From the project root, after installing the engine, use the read-only preflight.

```sh
engine/.venv/bin/countermove-arena --examples /path/to/unpacked-kit
```

With no directory, the command reports the same status as `GET /api/kit/status`. With a directory, it lists candidate documentation and data files for review. It skips hidden files, symlinks inside the kit, dependencies and files named like answers. It never executes starter code, reads data rows, sends messages, calls a provider or writes files. Exit status **2** means the official integration is pending, even if a folder contains plausible filenames.

## Connect the verified release

1. Confirm the organizer and read the track instructions. Check the input split, label set, output shape, ordering, validation command, permitted data and provider rules.
2. Implement the mapping in [kit_adapter.py](../engine/countermove/adapters/kit_adapter.py). Preserve source message IDs, speaker, chronology, deal boundaries and visibility. Keep missing facts unknown. Add contract tests against permitted kit examples.
3. Route each input through the same extraction, evidence checks and `analyze_thread` pipeline as the manager workspace. Obtain human approval before sharing any permitted data with a model provider. Never substitute demo fixtures for kit examples.
4. Validate completeness, uniqueness, allowed labels and exact schema before enabling output in [arena_cli.py](../engine/countermove/arena_cli.py). Use the official validator if supplied. Keep outputs machine-generated. Do not publish or submit as part of local validation.

## Check the local engine

```sh
engine/.venv/bin/countermove-bench
engine/.venv/bin/python -m pytest -q engine/tests/test_arena.py
```

The benchmark replays saved synthetic Northline extractions and varies the date of a signed booking. It tests nine flexible and mandatory scenarios, including exact 30- and 90-day boundaries, the feasible range, fixed fee and launch, withdrawal when no offer fits and selected private details in draft text. Each expected result is used only after inference. The command exits **1** on any failed check. It makes no model calls and measures neither extraction accuracy nor Arena performance.

The manual Codex command accepts only the six bundled demonstration snapshots. It does not infer an Arena schema or produce competition files. An official adapter would need a separate, manually approved input path after validation of the kit README. The readiness command returned the expected pending code 2 on this check.
