"""Prove that a non-schema failure cannot satisfy the echo smoke's negative case."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch

base, candidate, conformance, echo = map(Path, sys.argv[1:])
real_run = subprocess.run
stub_hits = 0

def unrelated_error(argv, *args, **kwargs):
    global stub_hits
    frame = json.loads(argv[argv.index("--probe-params") + 1])
    if frame and frame["call"]["args"] == {"text": 42}:
        stub_hits += 1
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="fixture: unrelated process failure")
    return real_run(argv, *args, **kwargs)

def regress(path):
    with patch.object(subprocess, "run", unrelated_error), patch.object(sys, "argv", [
        str(path), "--conformance", str(conformance), "--module", str(echo),
    ]):
        runpy.run_path(str(path), run_name="__main__")

regress(base)
try:
    regress(candidate)
except AssertionError as e:
    assert "expected the module's string-schema rejection" in str(e), e
    assert "fixture: unrelated process failure" in str(e), e
else:
    raise AssertionError("candidate falsely accepted an unrelated error")
assert stub_hits == 2
print("Old smoke accepted unrelated failure; updated smoke correctly rejected it.")
