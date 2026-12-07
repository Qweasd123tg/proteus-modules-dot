#!/usr/bin/env python3
"""Deterministic cross-process witnesses for a retired-generation authority."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import tempfile
import time

p = argparse.ArgumentParser()
p.add_argument("--binary", type=Path, required=True)
p.add_argument("--scratch", type=Path, required=True)
args = p.parse_args()
binary = args.binary.resolve(strict=True)

@contextmanager
def workspace():
    with tempfile.TemporaryDirectory(prefix="native-", dir=args.scratch.resolve()) as d:
        d = Path(d)
        (d / "authority").touch(exist_ok=False)
        (d / "selection").write_text("1 A - -\n")
        (d / "quarantine").mkdir()
        # C is an unselected stage, not retired. Z is a partial state file left by another writer.
        (d / "stage-selection-Z").write_text("not an authoritative record")
        for name in "ABC":
            generation = d / "generations" / name
            generation.mkdir(parents=True)
            (generation / ".lease").touch(exist_ok=False)
            (generation / "asset").write_text(name)
        yield d

def cmd(root, op, *values):
    return [str(binary), op, str(root), *map(str, values)]

def call(root, op, *values, expected, succeeds=True):
    result = subprocess.run(cmd(root, op, *values), capture_output=True, text=True, timeout=10)
    assert (result.returncode == 0) == succeeds, result
    value = result.stdout.strip() if succeeds else result.stderr.strip()
    assert expected in value, result
    return value

def start(root, op, *values):
    return subprocess.Popen(cmd(root, op, *values), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)

def finish(proc, expected):
    out, err = proc.communicate(timeout=10)
    assert (proc.returncode, out.strip(), err) == (0, expected, ""), (proc.args, out, err)

def wait(root, name):
    until = time.monotonic() + 8
    while not (root / name).exists():
        assert time.monotonic() < until, name
        time.sleep(0.005)

def overlap(winner):
    loser = "rollback" if winner == "finalize" else "finalize"
    with workspace() as root:
        call(root, "publish", "B", 1, expected="published")
        call(root, "collect", "A", expected="protected")
        call(root, "collect", "C", expected="not-retired")
        holder = start(root, winner, 2, "hold")
        wait(root, "critical-section")
        challenger = start(root, loser, 2, "announce")
        sweeper = start(root, "collect", "A", "announce")
        wait(root, "contender")
        wait(root, "collector")
        assert holder.poll() is None and challenger.poll() is None and sweeper.poll() is None
        (root / "release-owner").touch(exist_ok=False)
        finish(holder, "finalized" if winner == "finalize" else "rolled-back")
        finish(challenger, "stale")
        finish(sweeper, "quarantined" if winner == "finalize" else "protected")
        active, retired = ("B", "A") if winner == "finalize" else ("A", "B")
        assert (root / "selection").read_text() == f"3 {active} - {retired}\n"
        if winner == "rollback":
            call(root, "collect", "B", expected="quarantined")
        assert (root / "generations" / active / "asset").read_text() == active
        assert not (root / "generations" / retired).exists()
        assert (root / "quarantine" / retired / "asset").read_text() == retired
        assert (root / "generations" / "C" / "asset").read_text() == "C"
        call(root, "collect", retired, expected="already-detached")
        call(root, "publish", retired, 3, expected="not-publishable")
        return {"commit_winner": winner, "stale_loser": loser, "active": active,
                "retired_detached_intact": retired, "unselected_stage_preserved": "C"}

def unresolved_or_bad_state():
    with workspace() as root:
        call(root, "publish", "B", 1, expected="published")
        call(root, "finalize", 2, expected="finalized")
        path = root / "generations" / "A"
        (path / ".launch-fixture").touch(exist_ok=False)
        call(root, "collect", "A", expected="unconfirmed-exit")
        assert (path / "asset").read_text() == "A"
        # A second Desktop must not smooth over a corrupted authority and reclaim.
        (root / "selection").write_text("3 B - A,B\n")
        call(root, "collect", "A", expected="overlapping or invalid selection state", succeeds=False)
        assert (path / "asset").read_text() == "A"
        assert not any((root / "quarantine").iterdir())
        return {"unconfirmed_intent_keeps_generation": True,
                "malformed_authority_keeps_generation": True}

print(json.dumps({"scenarios": [overlap("rollback"), overlap("finalize"), unresolved_or_bad_state()]},
                 ensure_ascii=False, indent=2))
