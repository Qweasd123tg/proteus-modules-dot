#!/usr/bin/env python3
"""Ordinary native HTTP and stdio UsageSummary on a disposable fake-model workspace."""
from contextlib import contextmanager
from pathlib import Path
import argparse
import hashlib
import http.client
import json
import os
import secrets
import select
import signal
import subprocess
import tempfile
import time
import tomllib
import urllib.parse

p = argparse.ArgumentParser()
for arg in ("cli", "build-receipt", "profile-template", "reference", "worker", "output"):
    p.add_argument("--" + arg, required=True, type=Path)
a = p.parse_args()
out = a.output.resolve(strict=False)
assert not out.exists()
tree = "a08def9163b5e82efbce95de0da8e745deb2f4c9"
pinned = {
    "cli": "3797593002b2919769045373ad1ad0c82f2cafab536f65fbfaaea9a7ac888358",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "worker": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
}
def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
meta = json.loads(a.build_receipt.read_text())
assert meta["tree"] == tree and meta["elf_sha256"] == pinned["cli"]
for key, sha in pinned.items():
    assert digest(getattr(a, key)) == sha, key
assert digest(a.profile_template) == "b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9"
cfg = tomllib.loads(a.profile_template.read_text())
cfg.pop("instructions", None)
cfg["components"]["reference-agent"]["command"] = str(a.reference.resolve())
cfg["components"]["session-storage"]["command"] = str(a.worker.resolve())
scratch = out.parent

@contextmanager
def transport(kind, root, selector, log):
    config = root / "profile.json"
    if not config.exists():
        config.write_text(json.dumps(cfg))
    env = {k: str(root) for k in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
                                  "XDG_CACHE_HOME", "XDG_STATE_HOME", "TMPDIR")}
    env.update(PATH=os.defpath, LANG="C", TZ="UTC")
    cmd = [str(a.cli.resolve()), "--config", str(config), "--cwd", str(root),
           *selector, "server", kind]
    token = secrets.token_hex(24)
    if kind == "http":
        cmd += ["--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    with (scratch/log).open("xb") as err, subprocess.Popen(
         cmd, env=env, cwd=root, start_new_session=True, bufsize=0,
         stdin=subprocess.PIPE if kind == "stdio" else subprocess.DEVNULL,
         stdout=subprocess.PIPE, stderr=err) as proc:
        conn = None
        pending = b""
        addr = None
        def json_line(deadline):
            nonlocal pending
            while b"\n" not in pending:
                seconds = deadline - time.monotonic()
                assert seconds > 0 and select.select([proc.stdout], [], [], seconds)[0], "response timeout"
                chunk = os.read(proc.stdout.fileno(), 65536)
                assert chunk, ("unexpected EOF", proc.poll())
                pending += chunk
                assert len(pending) <= 2 << 20
            line, pending = pending.split(b"\n", 1)
            return json.loads(line)
        def req(method, path, value=None, auth=True):
            headers = {"Content-Type": "application/json"}
            if auth:
                headers["Authorization"] = "Bearer " + token
            body = None if value is None else json.dumps(value)
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            raw = response.read((2 << 20) + 1)
            assert len(raw) <= 2 << 20
            return response.status, json.loads(raw)
        def addressed(route, selected=None):
            path = addr if selected is None else selected
            assert path is not None
            return route + "?" + urllib.parse.urlencode({"session_dir": path})
        def call(name, rid, **kv):
            message = {"type": name, "id": rid, **kv}
            if kind == "http":
                route = "/request" if name == "shutdown" else addressed("/request")
                status, value = req("POST", route, message)
                assert status == 200, (name, status, value)
            else:
                proc.stdin.write((json.dumps(message) + "\n").encode())
                deadline = time.monotonic() + 18
                while True:
                    value = json_line(deadline)
                    if value.get("type") == "response" and value.get("id") == rid:
                        break
                    assert time.monotonic() < deadline
            assert value["id"] == rid and value["type"] == "response" and value["ok"] is True, value
            assert value.get("error") is None, value
            return value
        try:
            if kind == "http":
                ready = json_line(time.monotonic() + 12)
                url = urllib.parse.urlsplit(ready["origin"])
                assert ready["type"] == "http_ready" and url.scheme == "http" and url.hostname == "127.0.0.1"
                conn = http.client.HTTPConnection(url.hostname, url.port, timeout=12)
                status, bootstrap = req("GET", "/bootstrap")
                assert status == 200, bootstrap
                addr = bootstrap.get("session_dir")
                if addr is None:
                    status, result = req("POST", "/new-session", {"id": "fresh"})
                    assert status == 200 and result["ok"], result
                    addr = result["output"]["session_dir"]
            yield call, req, addressed
            call("shutdown", "stop")
            assert proc.wait(timeout=10) == 0
        finally:
            if conn is not None:
                conn.close()
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=5)

def snapshot(path):
    assert path.is_dir()
    def identity(p):
        s = p.lstat()
        assert not p.is_symlink()
        return (s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
                None if p.is_dir() else digest(p))
    return {str(f.relative_to(path)): identity(f) for f in (path, *path.rglob("*"))}

def check_usage(value, has_result):
    assert set(value) == {"session_id", "revision", "latest_turn_id", "requests"}, value
    assert isinstance(value["revision"], int) and value["revision"] >= 0
    if not has_result:
        assert value["requests"] == [] and value["latest_turn_id"] is None, value
    else:
        assert value["latest_turn_id"] is not None
        row, = value["requests"]
        assert row["status"] == "completed" and row["finished_at_ms"] is not None, row
        assert row["turn_id"] == value["latest_turn_id"], row
        assert row["model"]["model"] == "fake-tool-model", row
    return value

def run():
    report = {"core_tree": tree, "core_source_commit": meta["core_commit"],
              "binary_sha256": pinned, "fresh": {}, "stored": {}}
    empty = []
    for kind in ("stdio", "http"):
        with tempfile.TemporaryDirectory(prefix=kind + "-fresh-", dir=scratch) as t:
            root = Path(t)
            with transport(kind, root, ["--new-session"], "fresh-" + kind + ".stderr") as (call, req, addr):
                summary = call("config_summary", "before")["output"]
                path = Path(summary["session_dir"])
                assert path.is_relative_to(root) and not path.exists() and not list(root.rglob("journal.jsonl"))
                pair = [call("usage_summary", "usage") for _ in range(2)]
                assert pair[0] == pair[1]
                v = check_usage(pair[0]["output"], False)
                same_as_get = None
                if kind == "http":
                    status, payload = req("GET", addr("/usage"))
                    assert status == 200 and payload == v
                    same_as_get = True
                    status, _ = req("POST", addr("/request"), {"type": "usage_summary", "id": "unauth"}, auth=False)
                    assert status == 401
                    for route in ("/request", addr("/request", root / "missing-session")):
                        status, denied = req("POST", route, {"type": "usage_summary", "id": "no-address"})
                        assert status == 200 and denied["ok"] is False, denied
                        assert denied["id"] == "no-address" and denied["output"] is None
                        assert denied["error"] and isinstance(denied["error"], str)
                    report["fresh"]["http_auth_and_address_guards_passed"] = True
                assert not path.exists() and not list(root.rglob("journal.jsonl"))
                empty.append({k: x for k, x in pair[0].items() if k != "output"}
                             | {"output": {k: x for k, x in v.items() if k != "session_id"}})
                report["fresh"][kind] = {"empty_usage": True, "read_twice": True,
                                         "created_neither_session_directory_nor_journal": True,
                                         "matches_get_usage": same_as_get}
    assert empty[0] == empty[1], empty
    report["fresh"]["envelope_and_payload_equal_ignoring_independent_session_ids"] = True
    with tempfile.TemporaryDirectory(prefix="shared-stored-", dir=scratch) as t:
        root = Path(t)
        with transport("stdio", root, ["--new-session"], "writer.stderr") as (call, _, _):
            path = Path(call("config_summary", "writer")["output"]["session_dir"])
            assert path.is_relative_to(root) and not path.exists()
            sent = call("send", "writer-first", text="A synthetic greeting for a usage record")["output"]
            assert "Fake final answer." in sent["text"], sent
        journal = path / "journal.jsonl"
        assert journal.is_file() and list(root.rglob("journal.jsonl")) == [journal]
        before = digest(journal)
        comparisons = []
        for kind in ("http", "stdio"):
            with transport(kind, root, ["--resume-session", str(path)],
                           "cold-" + kind + ".stderr") as (call, req, addr):
                summary = call("config_summary", "selected")["output"]
                assert Path(summary["session_dir"]) == path
                before_read = snapshot(path)
                pair = [call("usage_summary", "usage") for _ in range(2)]
                assert pair[0] == pair[1]
                value = check_usage(pair[0]["output"], True)
                comparisons.append(pair[0])
                assert snapshot(path) == before_read
                same_as_get = None
                if kind == "http":
                    status, payload = req("GET", addr("/usage"))
                    assert status == 200 and payload == value
                    assert snapshot(path) == before_read
                    same_as_get = True
                assert digest(journal) == before
                report["stored"][kind] = {"one_settled_fake_request": True, "read_twice": True,
                                          "session_tree_hashes_inodes_mtime_ctime_unchanged_during_reads": True,
                                          "journal_unchanged": True, "matches_get_usage": same_as_get}
            assert digest(journal) == before and list(root.rglob("journal.jsonl")) == [journal]
        assert comparisons[0] == comparisons[1], comparisons
        report["stored"]["same_session_full_envelope_and_usage_equal"] = True
        report["stored"]["journal_sha256_before_and_after"] = before
        report["stored"]["model_request_status"] = comparisons[0]["output"]["requests"][0]["status"]
    report["limits"] = ["synthetic fixture, native processes", "completed/cold read, not timed Publishing path",
                        "no allocation, RSS or latency measurement", "filesystem snapshot excludes global diagnostics",
                        "normal CLI profile has storage configured; null/no-store is a separate handle case"]
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))

run()
