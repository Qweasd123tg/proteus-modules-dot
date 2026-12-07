#!/usr/bin/python3
"""Test-only launcher: count every attempt, then exec the pinned unmodified Core with identical argv."""
import json
import os
import sys
from pathlib import Path

# Generated alongside temporary test-only role profiles. Never read a user profile.
here = Path(__file__).resolve().parent
exe = (here / "core.path").read_text().strip()
profile = Path(sys.argv[sys.argv.index("--config") + 1]).resolve()
if profile not in {here / "alpha.json", here / "bravo.json"}:
    raise SystemExit("unexpected role configuration")
with (here / "attempts.jsonl").open("a", encoding="utf-8") as stream:
    print(json.dumps({"label": profile.stem, "pid": os.getpid()}), file=stream)
os.execv(exe, [exe, *sys.argv[1:]])
