"""Read-only inventory of a locally supplied OVO starter kit.

Only the organizer's README can establish the Arena schema. Finding files is
useful for review but cannot authenticate a kit or enable answer generation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def kit_status() -> dict[str, Any]:
    """Public status. Never expose host paths or files through the API."""
    return {
        "kit_available": False,
        "arena_integration": "pending",
        "reason": (
            "No verified OVO starter kit or Arena answer schema is bundled. "
            "Check the organizer's README before mapping input and output."
        ),
        "resources": "https://ovo-hack-48.devpost.com/resources",
    }


def inventory(root: Path) -> dict[str, list[str]]:
    """List likely documentation and data files without reading their content.

    Skip hidden files, symlinks, dependencies and answer files. The scan
    neither runs starter scripts nor loads other submissions.
    """
    if not root.is_dir():
        raise ValueError("Provide an unpacked kit directory with --examples.")
    files: dict[str, list[str]] = {"documentation": [], "data": []}
    pending = [root]
    while pending:
        folder = pending.pop()
        for path in folder.iterdir():
            name = path.name.lower()
            if (
                name.startswith(".")
                or path.is_symlink()
                or name
                in {
                    "node_modules",
                    "venv",
                    "__pycache__",
                    "dist",
                    "build",
                    "__macosx",
                }
            ):
                continue
            if path.is_dir():
                pending.append(path)
            elif path.is_file() and "answer" not in name:
                if name.startswith("readme") or name.endswith(".md"):
                    files["documentation"].append(str(path.relative_to(root)))
                elif path.suffix.lower() in {".json", ".jsonl", ".csv", ".ndjson"}:
                    files["data"].append(str(path.relative_to(root)))
    for names in files.values():
        names.sort()
    return files
