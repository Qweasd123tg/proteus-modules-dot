#!/usr/bin/env python3
"""Run only a fixed stale-first-CAS test against the SDK example's ELF."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
for arg in ("conformance", "counter", "scratch"):
    p.add_argument("--" + arg, type=Path, required=True)
p.add_argument("--expect", choices=("old", "patched"), required=True)
p.add_argument("--counter-sha", required=True)
a = p.parse_args()
conformance, counter, scratch = (
    x.resolve(strict=True) for x in (a.conformance, a.counter, a.scratch)
)
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
assert sha(conformance) == "71d91fbd7248206b966c4d48213fc3399c223867a22ad2aa0f6e1b06242fe597"
assert sha(counter) == a.counter_sha
base_counter = "ba192077c19e5fa12a70655374a24a4bb982f9424068cda8b01347ac78db2270"
assert a.counter_sha != base_counter or a.expect == "old"

def outcome(root, name, args):
    binding = {"slot": "tool", "module_id": "example.counter", "contract_version": "v7",
               "module_config": {"owner": "alpha"}}
    call = {"id": "first-cas", "name": name, "args": args, "surface": "function",
            "raw_arguments": None}
    payload = {"call": call, "cwd": str(root),
               "attribution": {"execution_id": "00000000-0000-4000-8000-000000000001", "agent": None},
               "skills": {"disabled": [], "packages": []}}
    cmd = [str(conformance), "--component-id", "counter-first-cas", "--cwd", str(root),
           "--export", json.dumps(binding), "--probe-export", "tool/example.counter",
           "--probe-method", "invoke", "--probe-params", json.dumps(payload), "--", str(counter)]
    raw = subprocess.check_output(cmd, text=True, timeout=10)
    res = json.loads(raw)
    assert res["handshake"] == res["probe"]["terminal"] == "success"
    result = res["probe"]["result"]["result"]
    assert result["call_id"] == "first-cas"
    return json.loads(result["output"]) if result["ok"] else result["error"]

def bump(root, expected):
    return outcome(root, "counter_bump", {"operation": f"{expected + 1:032x}",
                                         "expected": expected, "delta": 5})

with tempfile.TemporaryDirectory(dir=scratch, prefix="first-cas-") as d:
    root = Path(d)
    db = root / "counter-v1.sqlite"
    read = lambda: outcome(root, "counter_read", {})
    empty = {"revision": 0, "value": 0}
    one = {"revision": 1, "value": 5}
    assert read() == empty and not db.exists()
    assert bump(root, 1) == "revision conflict"
    after_file_bytes = db.stat().st_size if db.exists() else None
    after_read = read()
    if a.expect == "old":
        assert after_file_bytes == 0 and after_read == "unsupported state format", (after_file_bytes, after_read)
    else:
        assert after_file_bytes is None and after_read == empty, (after_file_bytes, after_read)
    assert bump(root, 0) == read() == one

    # An actual directory at the DB name is not an empty namespace; preserve
    # the I/O error instead of relabelling it as a stale revision.
    other = root / "invalid-storage"
    other.mkdir()
    (other / db.name).mkdir()
    io_failure = bump(other, 1)
    assert isinstance(io_failure, str) and io_failure != "revision conflict", io_failure
    assert (other / db.name).is_dir()
    print(json.dumps({"counter_sha256": a.counter_sha, "helper_sha256": sha(conformance),
                      "first_read": empty, "stale_first_write": "revision conflict",
                      "file_bytes_after_rejection": after_file_bytes,
                      "cold_read_after_rejection": after_read, "valid_commit_and_reopen": one,
                      "invalid_storage_still_an_io_error": True}, ensure_ascii=False, indent=2))
