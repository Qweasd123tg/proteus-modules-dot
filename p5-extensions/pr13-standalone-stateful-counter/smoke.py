#!/usr/bin/env python3
"""Check a standalone counter over stock ToolExport v7 through conformance."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--conformance", type=Path, required=True)
p.add_argument("--module", type=Path, required=True)
p.add_argument("--scratch", type=Path, default=None)
cli = p.parse_args()
conf, module = [x.resolve(strict=True) for x in (cli.conformance, cli.module)]

def worker(root, owner, name, params, error=None):
    export = {"slot": "tool", "module_id": "example.counter", "contract_version": "v7",
              "module_config": {"owner": owner}}
    if name is None:
        method, payload = "list", None
    else:
        method = "invoke"
        payload = {"call": {"id": "counter-smoke", "name": name, "args": params,
                            "surface": "function", "raw_arguments": None},
                   "cwd": str(root), "attribution": {
                       "execution_id": "00000000-0000-4000-8000-000000000001", "agent": None},
                   "skills": {"disabled": [], "packages": []}}
    command = [str(conf), "--component-id", f"example-counter-{owner}", "--cwd", str(root),
               "--export", json.dumps(export), "--probe-export", "tool/example.counter",
               "--probe-method", method, "--probe-params", json.dumps(payload), "--", str(module)]
    raw = subprocess.run(command, capture_output=True, text=True, timeout=12, check=True)
    checked = json.loads(raw.stdout)
    assert checked["handshake"] == "success", checked
    assert checked["probe"]["terminal"] == "success", checked
    result = checked["probe"]["result"]["result"]
    if name is None:
        return result
    assert result["call_id"] == "counter-smoke", result
    if error is not None:
        assert not result["ok"] and error in result["error"], result
        return
    if not result["ok"]:
        return result
    return json.loads(result["output"])

def value(rev, val):
    return {"revision": rev, "value": val}

def read(root, owner, error=None):
    return worker(root, owner, "counter_read", {}, error)

def bump(root, owner, op, rev, delta, error=None):
    return worker(root, owner, "counter_bump",
                  {"operation": f"{op:032x}", "expected": rev, "delta": delta}, error)

with tempfile.TemporaryDirectory(prefix="p5-counter-", dir=cli.scratch) as tmp:
    alpha, beta = (Path(tmp) / x for x in ("alpha", "beta"))
    alpha.mkdir(mode=0o700); beta.mkdir(mode=0o700)
    definitions = worker(alpha, "alpha", None, None)
    assert {d["spec"]["name"] for d in definitions} == {"counter_read", "counter_bump"}
    assert read(alpha, "alpha") == read(beta, "beta") == value(0, 0)
    assert not list(alpha.iterdir()) and not list(beta.iterdir()), "read created state"
    assert bump(alpha, "alpha", 1, 0, 5) == value(1, 5)
    assert bump(beta, "beta", 1, 0, 9) == value(1, 9)
    assert read(alpha, "alpha") == value(1, 5) and read(beta, "beta") == value(1, 9)
    assert bump(alpha, "alpha", 2, 1, 1) == value(2, 6)
    assert bump(alpha, "alpha", 1, 0, 5) == value(1, 5)
    bump(alpha, "alpha", 1, 0, 99, error="operation conflict")
    bump(alpha, "alpha", 3, 0, 99, error="revision conflict")
    read(alpha, "beta", error="wrong state owner")
    bump(alpha, "beta", 4, 2, 99, error="wrong state owner")
    assert read(alpha, "alpha") == value(2, 6) and read(beta, "beta") == value(1, 9)
    with ThreadPoolExecutor(max_workers=2) as pool:
        contenders = [pool.submit(bump, alpha, "alpha", op, 2, amount)
                      for op, amount in ((5, 10), (6, 20))]
        observed = [c.result() for c in contenders]
    good = [res for res in observed if res.get("revision") == 3]
    rejected = [res for res in observed if res.get("ok") is False]
    assert len(good) == len(rejected) == 1 and "revision conflict" in rejected[0]["error"], observed
    assert read(alpha, "alpha") == good[0] and read(beta, "beta") == value(1, 9)
    assert {f.name for f in alpha.iterdir()} == {f.name for f in beta.iterdir()} == {"counter-v1.sqlite"}
    for rev in range(3, 64):
        assert bump(alpha, "alpha", 100 + rev, rev, 0) == value(rev + 1, good[0]["value"])
    bump(alpha, "alpha", 164, 64, 1, error="receipt quota exceeded")
    assert bump(alpha, "alpha", 1, 0, 5) == value(1, 5)
    assert read(alpha, "alpha") == value(64, good[0]["value"])
    beta_db = beta / "counter-v1.sqlite"
    connection = sqlite3.connect(beta_db)
    try:
        connection.execute("PRAGMA user_version=2")
    finally:
        connection.close()
    before = beta_db.read_bytes()
    read(beta, "beta", error="unsupported state format")
    bump(beta, "beta", 2, 1, 1, error="unsupported state format")
    assert beta_db.read_bytes() == before
print(json.dumps({"scope":"standalone SDK/tool v7 via conformance; two distinct process cwd; not OS sandbox or host grants",
                  "pass":["list", "no-write empty read", "separate persisted owners", "cold reopen",
                          "exact retry", "changed retry rejected", "stale revision rejected",
                          "wrong-owner read/write rejected", "parallel CAS only one writer wins", "quota preserves old retries", "wrong schema is not overwritten"]}, indent=2))
