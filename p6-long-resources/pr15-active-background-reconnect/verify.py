"""Real HTTP reconnect to same Proteus Core: an active peer survives owner reconnect and is interrupted exactly once."""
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
               "max_idle_processes": 0}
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
        cli: "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
        storage: "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
        reference: "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
        helper: "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
        policy: "a8d76bbd98c85930aa4794382ce8c5e5fc23eaf77fdc26fd9d3f012583472407",
    }
    if args.output.resolve() in {*expected, Path(__file__).resolve(), here / "held_peer.py"}:
        raise ValueError("output must not overwrite a verified input")
    for file, digest in expected.items():
        assert sha(file) == digest, file
    worker_source = here / "held_peer.py"
    with tempfile.TemporaryDirectory(dir=here, prefix="scratch-") as work, tempfile.TemporaryFile(mode="w+", encoding="utf-8", dir=work) as err:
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

                def request(conn, path, body):
                    conn.request("POST", path, json.dumps(body), headers)
                    res = conn.getresponse()
                    raw = res.read(2 << 20)
                    assert res.status == 200, (path, res.status, raw[:500])
                    result = json.loads(raw)
                    assert result["ok"], (path, result)
                    return result.get("output")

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
                                return conn, resp, str(uuid.UUID(event["snapshot"]["session_id"]))
                        raise RuntimeError("no session snapshot")
                    except BaseException:
                        conn.close()
                        raise

                def same(row, receipt, status):
                    assert row["path"] == receipt["path"] and row["generation"] == receipt["generation"], row
                    assert row["status"] == status, row
                    return {key: row[key] for key in ("path", "generation", "status")}
                def only_row(conn, path, receipt, status):
                    row, = send(conn, path, "fixture list")["agents"]
                    return same(row, receipt, status)
                def peer_pid(slot):
                    marker = root / ("leaf-" + slot + ".started")
                    for _ in range(200):
                        if marker.is_file():
                            return json.loads(marker.read_text())["worker_pid"]
                        time.sleep(.01)
                    raise RuntimeError(f"peer {slot} did not start")
                def snapshot_id(path):
                    stream, response, ident = attach_events(path)
                    response.close()
                    stream.close()
                    return ident
                def terminal(conn, path, receipt, status):
                    result = send(conn, path, "fixture wait")
                    assert result["timed_out"] is False, result
                    row, = result["agents"]
                    return same(row, receipt, status), row.get("summary")

                with contextlib.closing(connection()) as first:
                    a = request(first, "/new-session", {"id": "new_a"})["session_dir"]
                    b = request(first, "/new-session", {"id": "new_b"})["session_dir"]
                    assert a != b and all(Path(x).is_relative_to(root) for x in (a, b))
                    aid, bid = snapshot_id(a), snapshot_id(b)
                    assert aid != bid
                    # Both HTTP /send requests return a completed parent turn, not an accepted async handle.
                    ar = send(first, a, "fixture spawn a")
                    br = send(first, b, "fixture spawn b")
                    assert ar["path"] == br["path"] == "/root/probe" and ar["status"] == br["status"] == "running"
                    apid, bpid = peer_pid("a"), peer_pid("b")
                    assert apid != bpid
                    olda = only_row(first, a, ar, "running")
                    oldb = only_row(first, b, br, "running")
                    # The request client and its independent SSE sockets have now closed.
                assert proc.poll() is None and proc.pid == pid

                with contextlib.closing(connection()) as second:
                    resumed = request(second, "/resume", {"id": "reopen_A", "session_dir": a})
                    assert resumed["session_dir"] == a and snapshot_id(a) == aid
                    newa = only_row(second, a, ar, "running")
                    assert send(second, a, "fixture poll") == {"timed_out": True, "agents": []}
                    assert only_row(second, b, br, "running") == oldb
                    interrupted = send(second, a, "fixture interrupt")
                    assert interrupted == {"path": ar["path"], "status": "interrupt_requested"}, interrupted
                    ta, summarya = terminal(second, a, ar, "cancelled")
                    empty = {"timed_out": True, "agents": []}
                    drained1 = send(second, a, "fixture poll")
                    assert drained1 == empty, drained1
                    assert only_row(second, b, br, "running") == oldb
                    assert send(second, b, "fixture poll") == empty
                    assert not (root / "leaf-b.cancelled").exists()
                    assert not (root / "release-b").exists()
                    (root / "release-b").touch()
                    tb, summaryb = terminal(second, b, br, "completed")
                    assert summaryb == "B completed normally"
                    assert send(second, b, "fixture poll") == empty
                    repeated = send(second, a, "fixture interrupt")
                    assert repeated["path"] == ar["path"] and repeated["status"] == "already_terminal", repeated
                    drained2 = send(second, a, "fixture poll")
                    assert drained2 == empty
                    assert proc.poll() is None and proc.pid == pid
                    assert only_row(second, a, ar, "cancelled") == ta
                    child_saw_cancel = (root / "leaf-a.cancelled").exists()
                    assert child_saw_cancel, "owner leaf did not observe a cooperative cancel"
                    request(second, "/shutdown", {})
                assert proc.wait(timeout=8) == 0
                return {
                    "core_tree": "df224f14a01ac24aaa480e3d6ebd897963753366",
                    "core_sha256": expected[cli], "storage_sha256": expected[storage],
                    "synthetic_closed_workflow_sha256": sha(worker_source), "same_core_pid": True,
                    "independent_http_and_sse_clients": True, "distinct_session_uuids": True,
                    "returned_spawn_turns": 2, "distinct_live_child_workers": True,
                    "same_session_uuid_on_reconnect": True, "owner_before_disconnect": olda,
                    "owner_after_reconnect_next_turn": newa, "operator": "interrupt_agent",
                    "interrupt_receipt": interrupted, "owner_first_wait": ta,
                    "owner_empty_polls_after_terminal": [drained1, drained2],
                    "owner_repeated_interrupt": repeated, "owner_workflow_on_cancel_observed": child_saw_cancel,
                    "other_agent_after_owner_interrupt": oldb, "other_terminal": tb,
                    "other_reply": summaryb, "other_repeated_wait_empty": True,
                    "owner_terminal_delivery_count_observed_by_wait_agent": 1,
                    "core_restart_tested": False, "clean_shutdown": True,
                }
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
    with args.output.open("x", encoding="utf-8") as f:
        f.write(payload)
    print(payload, end="")
