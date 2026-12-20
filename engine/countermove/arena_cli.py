"""OVO Arena preflight. No model call, network, score or answer file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .adapters import kit_adapter


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="countermove-arena",
        description="Inspect the local starter kit without running code or producing answers.",
    )
    parser.add_argument("--examples", type=Path, help="Unpacked starter-kit directory")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("arena/answers.json"),
        help="Reserved for the verified adapter. No files are written.",
    )
    args = parser.parse_args(argv)
    status = kit_adapter.kit_status()
    if args.examples is not None:
        try:
            status["inventory"] = kit_adapter.inventory(args.examples)
        except (OSError, ValueError) as exc:
            status["inventory_error"] = str(exc)
    print(json.dumps(status, indent=2))
    print("ARENA PENDING. No answers.json written. See docs/ARENA.md.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
