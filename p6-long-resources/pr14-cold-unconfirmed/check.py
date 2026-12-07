#!/usr/bin/env python3
"""Exercise closed, hash-pinned SQLite test binaries and synthetic state only."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import tempfile
import time
from uuid import UUID

CORE_SHA = "c58e7d360b60e2aba27ceafce78a4cd61cc507a46222fc3963a0bb326e5450e3"
WORKER_SHA = "5455affc926c5a1474cdce9e9992c1833bb96621b5bcf161aca33e7d8a75bb96"
CORE_TREE = "d9ba5a0e9e95e383075ae93ee4158ad1648c11bb"
WORKER_TREE = "239c6b7555d124dc304d37823b9767bfe319fc42"
TEST = "process_adapters::config::opaque_cold_core_witness::opaque_cold_core_child"
SLOT = "record_store"
MODULE = "sqlite"
BODY = bytes((2, 0, 251, 13, 80))
BODY64 = base64.b64encode(BODY).decode()
FLOOR = 2**31
MIN_FREE = {"workspace": float("inf"), "tmp": float("inf")}
def uid(n):
    return str(UUID(int=n))

OP = uid(8)
EXPORT = {"slot": SLOT, "module_id": MODULE, "contract_version": "v1",
          "composition": "select_one", "host_features": [],
          "module_config": {"format": "sqlite-opaque-result/v2", "mode": "create_new",
                            "scope": uid(1),
                            "binding": {"log_id": uid(2), "execution_id": uid(3),
                                        "generation": uid(4),
                                        "admission": {"record_id": uid(5), "operation_id": uid(6)},
                                        "completion": {"record_id": uid(7), "operation_id": OP}}}}

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def guard(root):
    for name, path in (("workspace", root), ("tmp", "/tmp")):
        MIN_FREE[name] = min(MIN_FREE[name], shutil.disk_usage(path).free)
        assert MIN_FREE[name] > FLOOR, (name, "disk floor crossed")

def frame(index, method, params):
    req_id = f"h:1:{index}"
    if index:
        params = {"export": {"slot": SLOT, "module_id": MODULE},
                  "lineage": {"root_invocation_id": req_id, "parent_invocation_id": None, "depth": 0},
                  "params": params}
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}

def worker_initialize(worker, root, env, committed):
    messages = [
        frame(0, "initialize", {"protocol_version": "v3", "component_id": "record-store-private-test",
                                 "exports": [EXPORT]}),
        frame(1, "accepted", {"operation_id": OP, "max_bytes": 64}),
    ]
    if committed:
        messages.append(frame(2, "append_accepted", {"expected_sequence": 1, "operation_id": OP,
                                                   "body_base64": BODY64}))
    worker_env = dict(env, PROTEUS_INTERNAL_RECORD_STORE="sqlite-opaque-result-v2")
    answers = []
    buffered = b""
    with subprocess.Popen([worker], cwd=root, env=worker_env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        try:
            for message in messages:
                proc.stdin.write((json.dumps(message) + "\n").encode())
                proc.stdin.flush()
                deadline = time.monotonic() + 5
                while b"\n" not in buffered:
                    wait = max(0, deadline - time.monotonic())
                    assert select.select([proc.stdout], [], [], wait)[0], "no worker frame before deadline"
                    chunk = os.read(proc.stdout.fileno(), 4096)
                    assert chunk, "worker closed stdout before a reply"
                    buffered += chunk
                    assert len(buffered) <= 16 * 1024, "oversized fixture response"
                line, buffered = buffered.split(b"\n", 1)
                answers.append(json.loads(line))
            assert not buffered, "worker sent unsolicited trailing frame"
            proc.stdin.close()
            proc.stdin = None
            stdout, stderr = proc.communicate(timeout=5)
            assert proc.returncode == 0 and not stdout and not stderr, (proc.returncode, stdout, stderr)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    # The genuine writer has exited; there is no live connection in the Core reader.
    assert len(answers) == len(messages), answers
    for request, response in zip(messages, answers, strict=True):
        assert response["id"] == request["id"] and response.get("method") is None
        assert "error" not in response and "result" in response, response
    manifest, = answers[0]["result"]["exports"]
    assert manifest["slot"] == SLOT and manifest["module_id"] == MODULE
    assert manifest["contract_version"] == "v1" and manifest["module_features"] == []
    assert answers[1]["result"] == {"state": "unconfirmed"}, answers[1]
    if committed:
        receipt = answers[2]["result"]
        assert receipt["operation_id"] == OP and receipt["sequence"] == 2
        assert receipt["reference"]["bytes"] == len(BODY)
        assert receipt["reference"]["sha256"] == hashlib.sha256(BODY).hexdigest()
    return {"initialize": "accepted", "before_append_wire_state": "unconfirmed",
            "append_ack": "observed" if committed else "not_requested", "writer_exit": 0}

def cold_reader(core, worker, root, env):
    return subprocess.run([core, "--exact", TEST, "--ignored", "--test-threads=1", "--nocapture"],
                          env=dict(env, PROTEUS_TEST_OPAQUE_STORE_WORKER=str(worker),
                                   PROTEUS_TEST_OPAQUE_COLD_ROOT=str(root),
                                   PROTEUS_TEST_OPAQUE_COLD_ROLE="reader",
                                   PROTEUS_TEST_OPAQUE_COLD_OPERATION=OP),
                          cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)

def snapshot(root):
    found = {}
    for p in sorted(root.rglob("*")):
        assert not p.is_symlink(), p
        if p.is_file():
            if p.name == "records.sqlite-wal":
                assert p.stat().st_size == 0, "ordinary reader left nonempty WAL"
                continue
            if p.name == "records.sqlite-shm":
                continue
            found[str(p.relative_to(root))] = sha(p)
    return found

def cycle(core, worker, scratch):
    with tempfile.TemporaryDirectory(prefix="opaque-cold-fixture-", dir=scratch) as name:
        enclosing = Path(name).resolve()
        home = enclosing / "home"
        home.mkdir(mode=0o700)
        env = {"HOME": str(home), "TMPDIR": str(home), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
        out = {}
        for label in ("closed_before_append", "committed", "missing_store"):
            root = enclosing / label
            root.mkdir(mode=0o700)
            guard(scratch)
            prepared = (worker_initialize(worker, root, env, label == "committed")
                        if label != "missing_store" else {"initialize": "not_started"})
            before = snapshot(root)
            assert (bool(before) == (label != "missing_store")), before
            assert any(x.endswith(".opaque-result") for x in before) == (label == "committed"), before
            reader = cold_reader(core, worker, root, env)
            after = snapshot(root)
            assert before == after, (label, "cold read changed fixture files", before, after)
            guard(scratch)
            if label == "committed":
                assert reader.returncode == 0 and not reader.stderr, (reader.stdout, reader.stderr)
                lines = re.findall(r"P6_OPAQUE_BODY:([A-Za-z0-9+/=]+)", reader.stdout)
                assert lines == [BODY64] and "1 passed; 0 failed;" in reader.stdout, reader.stdout
                reason = "verified_accepted_body"
            else:
                assert reader.returncode == 101 and "0 passed; 1 failed;" in reader.stdout, reader
                assert "P6_OPAQUE_BODY:" not in reader.stdout
                if label == "closed_before_append":
                    assert reader.stderr.strip() == "Error: no accepted body", reader.stderr
                    reason = "wire_unconfirmed_mapped_to_no_accepted_body"
                else:
                    assert "no accepted body" not in reader.stderr, reader.stderr
                    assert "failed strict initialization" in reader.stderr, reader.stderr
                    reason = "empty_store_failed_before_read"
            prepared.update(cold_core_exit=reader.returncode, cold_core_reason=reason,
                            durable_files_byte_identical=True, durable_file_count=len(before),
                            sqlite_transient_sidecars_excluded=True)
            out[label] = prepared
        return out

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--worker", type=Path, required=True)
    p.add_argument("--scratch", type=Path, required=True)
    args = p.parse_args()
    core, worker, scratch = (p.resolve(strict=True) for p in (args.core, args.worker, args.scratch))
    assert sha(core) == CORE_SHA and sha(worker) == WORKER_SHA
    guard(scratch)
    first = cycle(core, worker, scratch)
    second = cycle(core, worker, scratch)
    assert first == second
    assert sha(core) == CORE_SHA and sha(worker) == WORKER_SHA
    print(json.dumps({"bounded_hybrid_test": True, "core_tree": CORE_TREE, "core_sha256": CORE_SHA,
                      "worker_tree": WORKER_TREE, "worker_sha256": WORKER_SHA, "repeat_count": 2,
                      "selector": TEST, "cases": first, "minimum_sampled_free_bytes": MIN_FREE,
                      "native": True, "built": False, "product_admission_exercised": False}, indent=2))

if __name__ == "__main__":
    main()
