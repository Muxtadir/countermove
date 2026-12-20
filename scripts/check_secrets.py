"""Fail closed without displaying any credential or matching file contents."""

import os
import re
import subprocess
from pathlib import Path

from dotenv import dotenv_values

root = Path(__file__).resolve().parents[1]
os.chdir(root)


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


patterns = [
    rb"gsk_[A-Za-z0-9_-]{20,}",
    rb"sk-(?:proj-|ant-)?[a-zA-Z0-9_-]{25,}",
    rb"gh[pousr]_[A-Za-z0-9]{25,}",
    rb"github_pat_[a-zA-Z0-9_]{30,}",
    rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    rb"rnd_[a-zA-Z0-9]{20,}",
    rb"AKIA[A-Z0-9]{16}",
    rb"https?://[^\s:/]+:[^\s/@]+@",
]
secrets = [
    value.encode()
    for name, value in dotenv_values(root / ".env", interpolate=False).items()
    if value
    and len(value) >= 12
    and name.endswith(("_KEY", "_SECRET", "_TOKEN", "_PASSWORD"))
]


def scan(data):
    if any(key in data for key in secrets) or any(re.search(p, data) for p in patterns):
        raise SystemExit("Possible credential detected. Publication blocked.")


names = git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0")
for name in filter(None, names):
    path = Path(os.fsdecode(name))
    if (
        path.name.startswith(".env") and path.name != ".env.example"
    ) or path.is_symlink():
        raise SystemExit("Unsafe tracked file. Publication blocked.")
    if path.is_file():
        scan(path.read_bytes())
for name in filter(None, git("ls-files", "-z", "--cached").split(b"\0")):
    scan(git("show", ":" + os.fsdecode(name)))
for sha in git("rev-list", "--all", "--objects", "--no-object-names").splitlines():
    scan(git("cat-file", "-p", sha.decode()))
for path in Path("web/dist").rglob("*"):
    if path.is_file():
        scan(path.read_bytes())
assert git("check-ignore", ".env").strip() == b".env"
print(
    "Passed local credential checks for working files, index, reachable Git objects and web build."
)
