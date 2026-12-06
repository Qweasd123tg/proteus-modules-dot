#!/usr/bin/env python3
"""Seed one tiny old session and distinguish durable execution from result presentation.

Run inside a read-only-root bwrap with only the requested scratch bound writable.
No network, real model, user data, rebuild, app restart, or power-loss claim.
"""
import argparse
import contextlib
import ctypes
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import signal
import sqlite3
import subprocess
import sys
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--core", required=True, type=Path)
parser.add_argument("--storage", required=True, type=Path)
parser.add_argument("--reference", required=True, type=Path)
parser.add_argument("--preflight", required=True, type=Path)
parser.add_argument("--hook", required=True, type=Path)
parser.add_argument("--work", required=True, type=Path)
parser.add_argument("--backend", required=True, choices=("sqlite", "jsonl"))
parser.add_argument("--completed", action="store_true")
a = parser.parse_args()

def filehash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

pins = {
    "core": "6e192e93f293ee3d77027da192dff073e4895840646f14430ef61d991b8b708d",
    "storage": "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686",
    "reference": "bcf0b16a2b63cc3c3649d9edb67bbca4940ff551437562013cd3d608c526545f",
    "preflight": "807de120574f245403b49ee9af20822c3b15b357bd34fd688a76bf65e082406a",
}
for name, digest in pins.items():
    path = getattr(a, name).resolve(strict=True)
    assert filehash(path) == digest, f"{name} build pin differs"
    setattr(a, name, path)
a.hook = a.hook.resolve(strict=True)
a.work = a.work.resolve()
a.work.mkdir(mode=0o700)  # require an entirely new/private run directory
for folder in ("project", "home", "config", "cache", "data", "state", "run", "temp"):
    (a.work / folder).mkdir(mode=0o700)
cwd = a.work / "project"
effect = cwd / "smoke.txt"
marker, release = a.work / "after-entered.json", a.work / "release"
config_file = a.work / "config.json"
env = dict(PATH="/usr/bin:/bin", HOME=str(a.work / "home"),
           XDG_CONFIG_HOME=str(a.work / "config"), XDG_CACHE_HOME=str(a.work / "cache"),
           XDG_DATA_HOME=str(a.work / "data"), XDG_STATE_HOME=str(a.work / "state"),
           XDG_RUNTIME_DIR=str(a.work / "run"), TMPDIR=str(a.work / "temp"),
           PYTHONDONTWRITEBYTECODE="1", LC_ALL="C", RUST_LOG="warn")
config = {
    "active_provider": "fake",
    "providers": {"fake": {"provider": "fake", "model": "fake-tool-model", "stream": True}},
    "modules": {"workflow": "coding.single_loop", "context": "simple", "policy": "allow_all",
                "session_storage": a.backend, "hooks": ["effect-gate"],
                "hook_events": {"effect-gate": ["after_tool"]}},
    "agent_control": {"surface": "none"},
    "tools": {"enabled": ["apply_patch"]},
    "permissions": {"mode": "normal"},
    "runtime": {"workflow_timeout_ms": 25000},
    "components": {
        "reference": {"command": str(a.reference), "exports": {
            "workflow": {"coding.single_loop": {}}, "context": {"simple": {}},
            "policy": {"allow_all": {}}, "tool": {"direct_patch": {}},
            "model": {"fake": {}},
        }},
        "storage": {"command": str(a.storage), "exports": {"session_storage": {a.backend: {}}},
                    "transport": {"max_frame_bytes": 134217728}},
        "effect-gate": {"command": "/usr/bin/python3", "args": ["-B", str(a.hook), str(marker), str(release)],
                        "exports": {"hook": {"effect-gate": {"timeout_ms": 22000}}}},
    },
    "module_config": {"model": {"fake": {"implementation": "fake"}}},
}
config_file.write_text(json.dumps(config), encoding="utf-8")

def storage_floor():
    assert shutil.disk_usage(a.work).free >= 2 * 1024**3, "workspace free space below floor"
    assert shutil.disk_usage("/tmp").free >= 562036736, "/tmp free space below floor"

def payload(row):
    if "entry" in row:
        return row["entry"]["payload"]
    wrapped = row["payload"]
    assert wrapped["storage"] == "inline"
    return wrapped["value"]

def kind(row):
    return row["entry"]["kind"] if "entry" in row else row["kind"]

def physical(session):
    if a.backend == "jsonl":
        data = (session / "journal.jsonl").read_bytes()
        assert data.endswith(b"\n")  # never accept a torn final frame
        values = [json.loads(line) for line in data.splitlines()]
    else:
        uri = (session / "journal.sqlite").as_uri() + "?mode=ro"
        # Do not set immutable=1: the test must read committed rows in WAL.
        with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
            db.execute("BEGIN")
            assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
            values = [json.loads(data) for seq, record_id, data in
                      db.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence")
                      if assert_row(seq, record_id, data)]
    assert len(values) > 0
    assert [v["session_seq"] for v in values] == list(range(1, len(values)+1))
    assert len({v["record_id"] for v in values}) == len(values)
    return values

def assert_row(seq, record_id, data):
    row = json.loads(data)
    assert (row["session_seq"], row["record_id"]) == (seq, record_id)
    return True

def oracle(values, call_id, identity, final):
    calls = [row for row in values if kind(row) == "tool_call_recorded"]
    assert len(calls) == 2
    req, res = calls
    assert payload(req)["phase"] == dict(phase="requested", owner={"owner": "workflow"})
    assert payload(res)["phase"] == dict(phase="resolved", resolution={"decision": "allowed"})
    assert payload(req)["call"] == payload(res)["call"]
    assert payload(req)["call"]["id"] == call_id
    assert payload(req)["call"]["name"] == "apply_patch"
    effects = [row for row in values if kind(row) == "tool_effect_recorded"]
    assert len(effects) == 1
    facts = [req, res, *effects]
    owner = tuple(req[k] for k in ("session_id", "execution_id", "thread_id", "turn_id"))
    assert all(owner)
    assert (owner[0], owner[2]) == identity
    assert all(tuple(row[k] for k in ("session_id", "execution_id", "thread_id", "turn_id")) == owner for row in facts)
    opening, = (row for row in values if kind(row) == "turn_opened")
    assert opening["turn_id"] == owner[3] and opening["session_seq"] < req["session_seq"]
    assert req["session_seq"] < res["session_seq"] < effects[0]["session_seq"]
    raw = payload(effects[0])["result"]
    assert raw["call_id"] == call_id and raw["ok"] and not raw.get("error")
    assert raw["output"] == "added smoke.txt" and raw["content"] == [], raw
    receipts = [row for row in values if kind(row) == "tool_result_recorded"]
    settlements = [row for row in values if kind(row) == "turn_settled"]
    if final:
        assert len(receipts) == len(settlements) == 1
        result = payload(receipts[0])["result"]
        assert all(result.get(k) == raw.get(k) for k in ("call_id", "ok", "error", "content", "output"))
        assert settlements[0]["turn_id"] == owner[3]
        assert payload(settlements[0])["status"] == "success"
        assert effects[0]["session_seq"] < receipts[0]["session_seq"] < settlements[0]["session_seq"]
    else:
        assert receipts == settlements == []
        assert values[-1]["record_id"] == effects[0]["record_id"]
    assert effect.read_bytes() == b"smoke\n"
    return dict(owner=owner, call_id=call_id, raw_result=raw, requested_seq=req["session_seq"],
                resolved_seq=res["session_seq"], effect_seq=effects[0]["session_seq"],
                final_results=len(receipts), settlements=len(settlements))

def anchor(session):
    names = ("journal.jsonl",) if a.backend == "jsonl" else (
        "journal.sqlite", "journal.sqlite-wal", "journal.sqlite-journal")
    # A read-only SQLite open may create an empty WAL/SHM pair as lock
    # housekeeping. Ignore only zero-byte WAL (contains no committed frames).
    return {name: filehash(session / name) for name in names
            if (session / name).is_file()
            and (name != "journal.sqlite-wal" or (session / name).stat().st_size)}

def accept_preflight(session):
    cmd = [a.preflight, a.backend, a.storage, session]
    result = subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=8, check=True)
    return json.loads(result.stdout)

def subreap():
    # Native component launcher creates separate process groups. Adopt only
    # descendants of this one harness so an abrupt Core exit can be cleaned up
    # without scanning process names or killing anything else.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0):  # PR_SET_CHILD_SUBREAPER (Linux)
        raise OSError(ctypes.get_errno(), "failed to set harness subreaper")

def await_workers():
    wait_end = time.monotonic() + 3
    while time.monotonic() < wait_end:
        while True:
            try:
                if os.waitpid(-1, os.WNOHANG)[0] == 0:
                    break
            except ChildProcessError:
                return
        time.sleep(.02)
    raise TimeoutError("one or more fixture processes did not exit on Core pipe EOF")


def send(proc, data):
    proc.stdin.write(json.dumps(data).encode()+b"\n")
    proc.stdin.flush()

def read_wire(proc, predicate, outfile, buffer):
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        pos = buffer.find(b"\n")
        if pos >= 0:
            row = json.loads(bytes(buffer[:pos]))
            del buffer[:pos+1]
            print(json.dumps(row), file=outfile, flush=True)
            if predicate(row):
                return row
            continue
        storage_floor()
        if not select.select([proc.stdout], [], [], max(0, deadline-time.monotonic()))[0]:
            break
        chunk = os.read(proc.stdout.fileno(), 8192)
        assert chunk, "stdio closed; see core log"
        buffer.extend(chunk)
        assert len(buffer) <= 1 << 20
    raise TimeoutError("missing stdio event or response")


def session_event(row):
    event = row.get("event", {})
    if row["type"] == "event" and event.get("type") == "runtime":
        return "SessionStarted" in event["envelope"]["event"]
    return False

storage_floor()
subreap()
cmd = [a.core, "--config", config_file, "--cwd", cwd, "--new-session", "server", "stdio"]
with (a.work / "core.stderr").open("xb") as log, (a.work / "core.jsonl").open("x") as wire:
    with subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=log, start_new_session=True) as proc:
        try:
            buffer = bytearray()
            start = read_wire(proc, session_event, wire, buffer)["event"]["envelope"]
            info = start["event"]["SessionStarted"]
            session = Path(info["session_dir"]).resolve()
            assert session.is_relative_to(a.work)
            identity = start["session_id"], start["thread_id"]
            send(proc, dict(type="send", id="synthetic-write", text="apply_patch"))
            until = time.monotonic()+7
            while not marker.is_file():
                storage_floor()
                assert proc.poll() is None
                if time.monotonic() >= until:
                    raise TimeoutError("synthetic AfterTool not reached; inspect core log")
                time.sleep(.02)
            # Exclusive AfterTool marker is tiny. A read concurrent with close can
            # see empty bytes; wait briefly for the closed, parseable marker.
            for _ in range(100):
                try:
                    call_id = json.loads(marker.read_bytes())["call_id"]
                    break
                except json.JSONDecodeError:
                    time.sleep(.005)
            else:
                raise RuntimeError("after-tool marker incomplete")
            assert session.resolve(strict=True).is_relative_to(a.work) and session.is_dir()
            before = physical(session)
            pending = oracle(before, call_id, identity, final=False)
            live = accept_preflight(session)
            assert live["record_counts"]["tool_effect"] == 1
            assert live["record_counts"].get("tool_result", 0) == 0
            assert live["record_counts"].get("turn_settled", 0) == 0
            assert live["history_messages"] == 2 and live["revision"]["history_revision"] == 2
            if a.completed:
                release.touch(exist_ok=False)
                reply = read_wire(proc, lambda r: r["type"] == "response" and r.get("id") == "synthetic-write", wire, buffer)
                assert reply["ok"], reply
                send(proc, dict(type="shutdown", id="done"))
                assert proc.wait(timeout=5) == 0
            else:
                # Do not request Ctrl+C, cancellation, shutdown, or resume. All
                # can cause Core to synthesize settlement or finish presentation.
                proc.kill()
                assert proc.wait(timeout=3) == -signal.SIGKILL
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=3)
            await_workers()
storage_floor()
canonical = anchor(session)
after = physical(session)
anchor_after_physical = anchor(session)
terminal = oracle(after, call_id, identity, final=a.completed)
cold1 = accept_preflight(session)
anchor_after_cold1 = anchor(session)
cold2 = accept_preflight(session)
assert cold1 == cold2
if not a.completed:
    assert before == after
    assert live == cold1
assert canonical == anchor_after_physical == anchor_after_cold1 == anchor(session)
result = dict(backend=a.backend, scenario="after_hook_released" if a.completed else "crash_before_result",
              source_pins=pins, hook_sha256=filehash(a.hook), pending_oracle=pending,
              final_oracle=terminal, cold=cold1, canonical_hashes=canonical,
              durable_file_sha256=filehash(effect), runtime_stopped_before_cold=True,
              cold_read_only_twice=True, no_power_loss_claim=True)
with (a.work / "result.json").open("x") as out:
    json.dump(result, out, indent=2)
    out.write("\n")
print(json.dumps(result, indent=2))
