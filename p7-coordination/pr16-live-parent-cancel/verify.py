"""Addressed transport cancellation of a real peer, with a live unrelated control."""
import argparse
import contextlib
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.parse
import uuid

here = Path(__file__).resolve().parent
def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("core-source", "cli", "worker", "reference", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    return parser.parse_args()



def sha(p):
    with p.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def config(worker, policy, selected, cli, storage, reference, leaf=None):
    def fixture(path, kind, export):
        return {"command": sys.executable, "args": ["-B", str(path)],
                "exports": {kind: {export: {}}}}
    control = {"binary": str(cli), "surface": "collaboration", "max_depth": 2,
               "max_idle_processes": 0, "cancel_grace_ms": 4000}
    if leaf is not None:
        control["roles"] = [{"name": "leaf", "description": "Closed fixed-result test role",
                             "config": str(leaf), "timeout_ms": 15000, "parallel_safe": True}]
    return {
        "active_provider": "fake",
        "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
        "modules": {"workflow": selected, "policy": "fixture_allow_all", "session_storage": "jsonl"},
        "components": {
            "worker": fixture(worker, "workflow", selected),
            "policy": fixture(policy, "policy", "fixture_allow_all"),
            "reference": {"command": str(reference), "exports": {"model": {"fake": {}}}},
            "storage": {"command": str(storage), "exports": {"session_storage": {"jsonl": {}}}},
        },
        "module_config": {"model": {"fake": {"implementation": "fake"}}},
        "agent_control": control,
    }


def verify(args):
    cli = args.cli.resolve(strict=True)
    storage = args.worker.resolve(strict=True)
    reference = args.reference.resolve(strict=True)
    source = args.core_source.resolve(strict=True)
    helper = source / "examples/modules/component_runtime.py"
    policy = source / "crates/proteus-core/tests/fixtures/process_allow_all_policy.py"
    expected = {
        cli: "3797593002b2919769045373ad1ad0c82f2cafab536f65fbfaaea9a7ac888358",
        storage: "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
        reference: "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
        helper: "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
        policy: "a8d76bbd98c85930aa4794382ce8c5e5fc23eaf77fdc26fd9d3f012583472407",
    }
    if args.output.resolve() in {*expected, Path(__file__).resolve(), here / "cancel_worker.py"}:
        raise ValueError("output must not overwrite a verified input")
    for file, digest in expected.items():
        assert sha(file) == digest, file
    worker_source = here / "cancel_worker.py"
    with tempfile.TemporaryDirectory(dir=here, prefix="scratch-") as work,             (here / "core-stderr.log").open("w+", encoding="utf-8") as err:
        root = Path(work)
        fixtures = root / "crates/proteus-core/tests/fixtures"
        fixtures.mkdir(parents=True)
        destination = root / "examples/modules"
        destination.mkdir(parents=True)
        shutil.copyfile(helper, destination / helper.name)
        worker_copy = Path(shutil.copyfile(worker_source, fixtures / worker_source.name))
        policy_copy = Path(shutil.copyfile(policy, fixtures / policy.name))
        leaf, driver = root / "leaf.json", root / "driver.json"
        leaf.write_text(json.dumps(config(worker_copy, policy_copy, "leaf", cli, storage, reference)))
        driver.write_text(json.dumps(config(worker_copy, policy_copy, "driver", cli, storage, reference, leaf)))
        env = {k: work for k in ("HOME", "TMPDIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                                  "XDG_STATE_HOME", "XDG_DATA_HOME", "PROTEUS_HOME")}
        env.update(PATH="/usr/bin:/bin", LANG="C")
        token = secrets.token_hex(24)
        headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
        argv = [str(cli), "--config", str(driver), "--cwd", work, "--new-session",
                "server", "http", "--host", "127.0.0.1", "--port", "0", "--token", token,
                "--ready-stdout"]
        with subprocess.Popen(argv, env=env, cwd=work, start_new_session=True,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err,
                              text=True) as proc:
            try:
                assert select.select([proc.stdout], [], [], 15)[0], "Core readiness timeout"
                ready = json.loads(proc.stdout.readline())
                address = urllib.parse.urlsplit(ready["origin"])
                assert ready["type"] == "http_ready"
                assert address.scheme == "http" and address.hostname == "127.0.0.1"
                pid = proc.pid

                def connection():
                    return http.client.HTTPConnection("127.0.0.1", address.port, timeout=12)

                def request(conn, path, body, *, ok=True):
                    conn.request("POST", path, json.dumps(body), headers)
                    res = conn.getresponse()
                    raw = res.read(2 << 20)
                    assert res.status == 200, (path, res.status, raw[:500])
                    result = json.loads(raw)
                    assert result["ok"] is ok, (path, result)
                    return result.get("output") if ok else result["error"]

                def send(conn, path, text):
                    value = request(conn, "/send", {
                        "id": str(uuid.uuid4()), "session_dir": path, "text": text})
                    return json.loads(value["text"])

                def attach_events(path):
                    conn = connection()
                    try:
                        query = urllib.parse.urlencode({"session_dir": path})
                        conn.request("GET", "/events?" + query, headers=headers)
                        resp = conn.getresponse()
                        assert resp.status == 200 and resp.headers.get_content_type() == "text/event-stream"
                        for _ in range(56):
                            line = resp.readline(1 << 20)
                            assert line, "SSE ended"
                            if not line.startswith(b"data: "):
                                continue
                            event = json.loads(line[6:]).get("event", {})
                            if event.get("type") == "session_snapshot":
                                return conn, resp, event["snapshot"]
                        raise RuntimeError("no session snapshot")
                    except BaseException:
                        conn.close()
                        raise

                def snapshot(path):
                    stream, response, value = attach_events(path)
                    response.close()
                    stream.close()
                    return value

                def within(check, label, seconds=7):
                    deadline = time.monotonic() + seconds
                    while time.monotonic() < deadline:
                        value = check()
                        if value:
                            return value
                        time.sleep(.03)
                    raise RuntimeError(f"fixture deadline: {label}")

                def file_marker(name):
                    path = root / name
                    return json.loads(path.read_text()) if path.is_file() else None

                def terminal(path, run):
                    execution = snapshot(path)["execution"]
                    previous = execution["last"]
                    if execution["active"] is None and previous and previous["run_id"] == run:
                        return previous["status"]
                    return None

                def target(path):
                    return "/cancel?" + urllib.parse.urlencode({"session_dir": path})

                with contextlib.closing(connection()) as conn:
                    a = request(conn, "/new-session", {"id": "new_a"})["session_dir"]
                    b = request(conn, "/new-session", {"id": "new_b"})["session_dir"]
                    assert a != b and all(Path(x).is_relative_to(root) for x in (a, b))
                    run_a, run_b = str(uuid.uuid4()), str(uuid.uuid4())
                    for path, run, slot in ((a, run_a, "a"), (b, run_b, "b")):
                        ack = request(conn, "/send-async", {
                            "id": run, "session_dir": path, "text": f"fixture hold {slot}"})
                        assert ack["accepted"] and not ack["queued"] and ack["run_id"] == run, ack
                    markers = {key: within(lambda k=key: file_marker(k + ".started"), key)
                               for key in ("driver-a", "leaf-a", "driver-b", "leaf-b")}
                    assert markers["driver-a"]["core_pid"] == markers["driver-b"]["core_pid"] == pid
                    assert len({pid, markers["leaf-a"]["core_pid"], markers["leaf-b"]["core_pid"]}) == 3
                    snap_a, snap_b = snapshot(a), snapshot(b)
                    assert str(uuid.UUID(snap_a["session_id"])) != str(uuid.UUID(snap_b["session_id"]))
                    assert snap_a["execution"]["active"]["run_id"] == run_a
                    assert snap_b["execution"]["active"]["run_id"] == run_b

                    denied = request(conn, target(b), {"id": "foreign", "target_id": run_a}, ok=False)
                    assert "unknown or completed run id for session" in denied, denied
                    assert snapshot(a)["execution"]["active"]["status"] == "running"
                    assert file_marker("leaf-a.cancelled") is None
                    request(conn, target(a), {"id": "addressed_cancel", "target_id": run_a})
                    child_cancel = within(lambda: file_marker("leaf-a.cancelled"), "leaf A cancel callback")
                    assert child_cancel == markers["leaf-a"], child_cancel
                    assert within(lambda: terminal(a, run_a), "parent A terminal") == "canceled"
                    left = send(conn, a, "fixture wait")
                    row, = left["agents"]
                    assert not left["timed_out"] and row["path"] == "/root/probe" and row["status"] == "cancelled", left
                    assert file_marker("leaf-b.cancelled") is None
                    assert snapshot(b)["execution"]["active"]["run_id"] == run_b
                    (root / "release-b").write_text("release", encoding="utf-8")
                    assert within(lambda: terminal(b, run_b), "parent B terminal") == "success"
                    right = send(conn, b, "fixture wait")
                    survivor, = right["agents"]
                    assert not right["timed_out"] and survivor["path"] == "/root/probe", right
                    assert survivor["status"] == "completed" and survivor["summary"] == "B completed normally"
                    assert file_marker("leaf-b.cancelled") is None
                    assert proc.poll() is None and proc.pid == pid
                    request(conn, "/shutdown", {})
                assert proc.wait(timeout=8) == 0
                return {
                    "core_tree": "a08def9163b5e82efbce95de0da8e745deb2f4c9",
                    "core_sha256": expected[cli], "worker_sha256": expected[storage],
                    "fixture_sha256": sha(worker_source), "same_core_pid": True,
                    "two_distinct_session_ids": True, "two_distinct_live_peer_core_pids": True,
                    "foreign_session_cancel_rejected": True,
                    "real_leaf_A_workflow_cancel_callback": True,
                    "addressed_parent_A_terminal": "canceled", "A_peer_terminal": "cancelled",
                    "unrelated_parent_B_completion": "success", "B_peer_terminal": "completed",
                    "clean_shutdown": True,
                }
            except BaseException:
                err.seek(0)
                print(err.read()[-3500:], file=sys.stderr)
                raise
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                        proc.wait()


if __name__ == "__main__":
    args = parse_args()
    result = verify(args)
    payload = json.dumps(result, indent=2) + "\n"
    args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
