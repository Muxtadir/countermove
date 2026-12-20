"""Export only the local synthetic narration using the macOS voice."""

import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent
build = root / "build"
build.mkdir(exist_ok=True)
for n, (_, _, words) in enumerate(json.loads((root / "chapters.json").read_text())):
    path = build / f"{n}.aiff"
    subprocess.run(["say", "-v", "Samantha", "-r", "170", "-o", str(path), words], check=True)
    assert path.stat().st_size > 10000
