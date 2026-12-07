"""Real HTTP reconnect to same Proteus Core: owner A can read its queued completion once."""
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
        cli: "3797593002b2919769045373ad1ad0c82f2cafab536f65fbfaaea9a7ac888358",
        storage: "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
        reference: "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
        helper: "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
        policy: "a8d76bbd98c85930aa4794382ce8c5e5fc23eaf77fdc26fd9d3f012583472407",
    }
    if args.output.resolve() in {*expected, Path(__file__).resolve(), here / "reconnect_worker.py"}:
        raise ValueError("output must not overwrite a verified input")
    for file, digest in expected.items():
        assert sha(file) == digest, file
    worker_source = here / "reconnect_worker.py"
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

                with contextlib.closing(connection()) as first:
                    a = request(first, "/new-session", {"id": "new_a"})["session_dir"]
                    b = request(first, "/new-session", {"id": "new_b"})["session_dir"]
                    assert a != b and all(Path(x).is_relative_to(root) for x in (a, b))
                    receipt = send(first, a, "fixture spawn")
                    assert receipt["path"] == "/root/probe" and receipt["status"] == "running"
                    for _ in range(30):
                        row, = send(first, a, "fixture list")["agents"]
                        assert row["path"] == receipt["path"]
                        if row["status"] == "completed":
                            assert "summary" not in row or row["summary"] is None
                            break
                        assert row["status"] in {"starting", "running"}, row
                        time.sleep(.1)
                    else:
                        raise RuntimeError("fixture child did not complete")
                    stream, response, original_id = attach_events(a)
                    response.close()
                    stream.close()
                assert proc.poll() is None and proc.pid == pid

                with contextlib.closing(connection()) as second:
                    empty_b = send(second, b, "fixture wait")
                    assert empty_b == {"timed_out": True, "agents": []}, empty_b
                    b_events, b_resp, b_id = attach_events(b)
                    b_resp.close()
                    b_events.close()
                    assert b_id != original_id
                    resumed = request(second, "/resume", {"id": "reopen", "session_dir": a})
                    assert resumed["session_dir"] == a
                    re_stream, re_resp, reopened_id = attach_events(a)
                    re_resp.close()
                    re_stream.close()
                    assert reopened_id == original_id
                    result = send(second, a, "fixture wait")
                    assert result["timed_out"] is False
                    completion, = result["agents"]
                    assert completion["path"] == receipt["path"]
                    assert completion["generation"] == receipt["generation"]
                    assert completion["status"] == "completed"
                    assert completion["summary"] == "closed peer result 4713", completion
                    drained = send(second, a, "fixture wait")
                    assert drained == {"timed_out": True, "agents": []}, drained
                    assert proc.poll() is None and proc.pid == pid
                    request(second, "/shutdown", {})
                assert proc.wait(timeout=8) == 0
                return {
                    "core_tree": "a08def9163b5e82efbce95de0da8e745deb2f4c9",
                    "core_sha256": expected[cli], "worker_sha256": expected[storage],
                    "fixture_sha256": sha(worker_source), "same_core_pid": True,
                    "two_distinct_session_ids": True, "original_session_uuid_reopened": True,
                    "completion_before_disconnect": "completed/unread",
                    "foreign_wait": empty_b, "owner_ready": result["timed_out"] is False,
                    "owner_completion": {k: completion[k] for k in ("path", "generation", "status", "summary")},
                    "owner_second_wait": drained, "clean_shutdown": True,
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
    args.output.write_text(payload, encoding="utf-8")
    print(payload, end="")
