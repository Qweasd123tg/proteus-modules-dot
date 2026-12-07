#!/usr/bin/env python3
"""Drive the exact private Core E1 startup seam using E0b synthetic sessions.
Neither a CLI launch nor restored chat continuation is part of this check.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

PINS = {
    "controller": "8bc0ffcc43cd0ec5d23ca7f334bf8e82b6dc553ca4281abf559551f826c9e09b",
    "fixture": "4a856b03faee87c296fe1fbb667bab3ac6f0a10063a9bcad7d452ec102d169b0",
    "worker": "57f6aa44cf0f4ee2c0ffc6cc0dbcd02376f710cb5e78ffa85cba2913055ece9a",
}
TEST = "app_server::startup::e1_native::saved_stock_before_startup_selection"
FLOOR = 2 << 30

def check(ok, why):
    if not ok:
        raise ValueError(why)

def disk(tmp, workspace):
    check(all(shutil.disk_usage(p).free >= FLOOR for p in (tmp, workspace)),
          "native stand below 2 GiB reserve")

def unique(pairs):
    result = {}
    for k, v in pairs:
        check(k not in result, "duplicate report field")
        result[k] = v
    return result

def run_one(h, args, base, backend, native):
    lane = h["mkdir"](base / backend)
    producer_cwd, producer_env = h["env_of"](lane, "producer")
    case = h["fixture"](native["fixture"], producer_cwd, producer_env, backend)
    donors = ("retired", "sibling")
    before = {k:h["session_guard"](case[k]) for k in donors}
    test_cwd, env = h["env_of"](lane, "core")
    env.update(PROTEUS_E1_CASE_JSON=json.dumps(case, separators=(",", ":")),
               PROTEUS_E1_WORKER_ELF=str(native["worker"]),
               PROTEUS_E1_WORKER_SHA256=PINS["worker"])
    values = h["libtest"](native["core"], TEST, test_cwd, env, ["E1_ROUTING_JSON"])
    result = json.loads(values["E1_ROUTING_JSON"], object_pairs_hook=unique)
    summary = witness(result, backend, case)
    after = {k:h["session_guard"](case[k]) for k in donors}
    check(before == after, "stock donor or control bytes changed")
    return dict(**summary, donor_and_control_bytes_unchanged=True)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--e0b-controller", type=Path, required=True)
    for n in ("fixture", "worker", "core"):
        ap.add_argument("--" + n + "-elf", type=Path, required=True)
    ap.add_argument("--core-sha256", required=True)
    ap.add_argument("--native-lock", type=Path, required=True)
    a = ap.parse_args()
    os.umask(0o077)
    helper = a.e0b_controller.resolve(strict=True)
    with helper.open("rb") as f:
        check(hashlib.file_digest(f, "sha256").hexdigest() == PINS["controller"],
              "unexpected reference controller")
    h = runpy.run_path(str(helper))
    pins = dict(PINS, core=a.core_sha256)
    tags = ("fixture", "worker", "core")
    native = {n:h["elf"](getattr(a, n+"_elf"), pins[n]) for n in tags}
    check(len(set(native.values())) == len(tags), "native inputs must differ")
    workspace = a.native_lock.resolve(strict=True).parent
    with a.native_lock.open("rb") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        disk(tempfile.gettempdir(), workspace)
        with tempfile.TemporaryDirectory(prefix="proteus-e1-") as tmp:
            base = Path(tmp).resolve()
            results = {}
            for backend in ("jsonl", "sqlite"):
                disk(base, workspace)
                results[backend] = run_one(h, a, base, backend, native)
                disk(base, workspace)
        for n, p in native.items():
            h["elf"](p, pins[n])
    print(json.dumps(dict(scope="exact-core-private-startup-decision-only",
                          result="passed", backends=results,
                          cli_or_desktop_started=False, continuing_write_tested=False,
                          native_sha256={n:pins[n] for n in tags}), sort_keys=True))

EXPECTED = {
    "legacy_exact": 2, "committed_genesis": 2,
    "uuid_refusals": 2, "profile_refusals": 1,
    "descriptor_refusals": 2, "backend_refusals": 1,
}

def witness(result, backend, case):
    check(type(result) is dict and result.get("backend") == backend, "wrong backend in Core receipt")
    for label in ("retired", "sibling"):
        check(result.get(label+"_uuid") == case[label]["session"]["session_id"],
              "Core did not bind receipt to the producer's slots")
    counts = result.get("operations")
    check(type(counts) is dict and set(counts) == set(EXPECTED), "unexpected Core check inventory")
    check(all(type(counts[k]) is int and counts[k] == v for k,v in EXPECTED.items()),
          "unexpected Core check counts")
    return dict(decisions_checked=counts, independently_bound_stock_uuids=True)

if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, KeyError, IndexError, ValueError, TypeError, OSError, subprocess.SubprocessError) as exc:
        # Don't publish raw locators, local paths or child output on error.
        text = str(exc) if type(exc) is RuntimeError else type(exc).__name__
        print("E1 check failed:", text, file=sys.stderr)
        sys.exit(1)
