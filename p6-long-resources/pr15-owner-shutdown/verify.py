"""Exact local native HTTP Core shutdown with one detached live collaboration child per owner."""
import argparse
from contextlib import ExitStack, closing, contextmanager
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
from urllib.parse import urlsplit
import uuid

HERE = Path(__file__).resolve().parent
TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
PINS = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "helper": "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
}


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def profile(files, top, binding, roles):
    def module(slot, component):
        return {"command": sys.executable, "args": ["-B", str(top / "worker.py")],
                "exports": {slot: {component: {}}}}
    return {
        "active_provider": "fake", "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
        "modules": {"workflow": binding, "policy": "fixture_closed", "session_storage": "jsonl"},
        "components": {"w": module("workflow", binding), "p": module("policy", "fixture_closed"),
                       "ref": {"command": str(files["reference"]), "exports": {"model": {"fake": {}}}},
                       "storage": {"command": str(files["storage"]), "exports": {"session_storage": {"jsonl": {}}}}},
        "module_config": {"model": {"fake": {"implementation": "fake"}}},
        "event_log": {"path": str(top / f"{binding}.jsonl")},
        "agent_control": {"binary": str(top / "child_exec.py"), "surface": "collaboration", "max_depth": 2,
                          "max_parallel": 2, "max_idle_processes": 0, "roles": roles},
    }


@contextmanager
def owner(files, top):
    top.mkdir(mode=0o700)
    wd = top / "work"
    wd.mkdir(mode=0o700)
    for name in ("worker.py", "child_exec.py"):
        shutil.copyfile(HERE / name, top / name)
    shutil.copyfile(files["helper"], top / "component_runtime.py")
    (top / "child_exec.py").chmod(0o700)
    (top / "core.path").write_text(str(files["cli"]))
    leaf = top / "alpha.json"
    leaf.write_text(json.dumps(profile(files, top, "leaf", [])))
    parent = top / "owner.json"
    parent.write_text(json.dumps(profile(files, top, "owner", [
        {"name": "alpha", "description": "closed local shutdown fixture", "config": str(leaf),
         "parallel_safe": True, "timeout_ms": 25000},
    ])))
    env = {k: str(wd) for k in ("HOME", "TMPDIR", "PROTEUS_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                                "XDG_STATE_HOME", "XDG_DATA_HOME")}
    env.update(PATH="/usr/bin:/bin", LANG="C")
    token = secrets.token_hex(24)
    with tempfile.TemporaryFile(mode="w+t", dir=top) as err, subprocess.Popen(
        [str(files["cli"]), "--config", str(parent), "--cwd", str(wd), "--new-session",
         "server", "http", "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"],
        env=env, cwd=wd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=err,
        start_new_session=True, text=True,
    ) as proc:
        try:
            check(select.select([proc.stdout], [], [], 12)[0], "Core startup timeout")
            ready = json.loads(proc.stdout.readline())
            url = urlsplit(ready["origin"])
            check(ready["type"] == "http_ready" and url.scheme == "http" and url.hostname == "127.0.0.1", "not loopback readiness")
            with closing(http.client.HTTPConnection("127.0.0.1", url.port, timeout=10)) as conn:
                def request(path, body):
                    conn.request("POST", path, json.dumps(body), {"Content-Type": "application/json",
                                                                 "Authorization": "Bearer " + token})
                    response = conn.getresponse()
                    data = json.loads(response.read(2 << 20))
                    check(response.status == 200 and data["ok"], (path, response.status, data))
                    return data.get("output")
                session = request("/new-session", {"id": "allocate"})["session_dir"]
                check(Path(session).resolve().is_relative_to(top), f"session escaped scratch: {session}")
                def send(text):
                    return json.loads(request("/send", {"text": text, "session_dir": session,
                                                       "id": str(uuid.uuid4())})["text"])
                yield wd, proc, request, send
        except Exception:
            err.seek(0)
            diag = err.read()[-1200:]
            if diag:
                print(diag, file=sys.stderr)
            raise
        finally:
            if proc.poll() is None:
                (wd / "release").touch(exist_ok=True)
                # This group came from exactly this still-live private Popen, with start_new_session=True.
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=4)


def pid_probe(stack, wd, proc, cli):
    until = time.monotonic() + 5
    while not (wd / "entered").is_file():
        check(proc.poll() is None and time.monotonic() < until, "child did not enter Workflow")
        time.sleep(.01)
    marked = json.loads((wd / "entered").read_text())
    child, worker = marked["child_core_pid"], marked["workflow_pid"]
    launch, = (json.loads(s) for s in (wd.parent / "attempts.jsonl").read_text().splitlines())
    check(launch == {"label": "alpha", "pid": child}, "unexpected worker launcher receipt")
    def descended(pid, ancestor):
        seen = set()
        while pid > 1 and pid not in seen and len(seen) < 8:
            if pid == ancestor:
                return True
            seen.add(pid)
            status = dict(line.split(":", 1) for line in Path(f"/proc/{pid}/status").read_text().splitlines() if ":" in line)
            if int(status["Tgid"]) == ancestor:
                return True
            pid = int(status["PPid"])
        return False
    check(all(type(pid) is int and pid > 1 for pid in (child, worker))
          and descended(child, proc.pid) and descended(worker, child),
          "wrong isolated process ancestry")
    worker_args = Path(f"/proc/{worker}/cmdline").read_bytes().split(b"\x00")
    check(os.fsencode(wd.parent / "worker.py") in worker_args, "wrong isolated worker script")
    check(os.path.samefile(Path(f"/proc/{child}/exe"), cli), "wrong selected leaf")
    expected_args = ["--config", str(wd.parent / "alpha.json"), "--cwd", str(wd)]
    actual = Path(f"/proc/{child}/cmdline").read_bytes().split(b"\x00")
    i = actual.index(b"--config")
    check(actual[i:i + 4] == [os.fsencode(s) for s in expected_args], "not the isolated leaf profile")
    polls = {}
    for k, pid in (("child_core", child), ("workflow_worker", worker)):
        fd = os.pidfd_open(pid)
        stack.callback(os.close, fd)
        polls[k] = select.poll()
        polls[k].register(fd, select.POLLIN)
        check(not polls[k].poll(0), "process already gone")
    return marked, polls


def events(path, variant):
    return [row[variant] for line in path.read_text().splitlines()
            if variant in (row := json.loads(line)["event"])]


def verify(args):
    files = {k: getattr(args, k).resolve(strict=True) for k in ("cli", "reference", "storage")}
    files["helper"] = args.core_source.resolve(strict=True) / "examples/modules/component_runtime.py"
    check({k: sha(p) for k, p in files.items()} == PINS, "pinned inputs mismatch")
    with tempfile.TemporaryDirectory(dir=args.scratch.resolve(strict=True), prefix="closed-owner-") as tmp:
        with ExitStack() as stack:
            wa, pa, req_a, send_a = stack.enter_context(owner(files, Path(tmp) / "a"))
            wb, pb, req_b, send_b = stack.enter_context(owner(files, Path(tmp) / "b"))
            first_a, first_b = send_a("fixture start"), send_b("fixture start")
            for r in (first_a, first_b):
                check(r["path"] == "/root/peer" and r["status"] == "running", "unexpected parent outcome")
            ia, fa = pid_probe(stack, wa, pa, files["cli"])
            ib, fb = pid_probe(stack, wb, pb, files["cli"])
            check(len({pa.pid, pb.pid, *ia.values(), *ib.values()}) == 6, "not two independent owners")
            starts_a = events(wa.parent / "owner.jsonl", "SubagentStarted")
            starts_b = events(wb.parent / "owner.jsonl", "SubagentStarted")
            check(len(starts_a) == len(starts_b) == 1
                  and starts_a[0]["child_thread_id"] != starts_b[0]["child_thread_id"], "not two distinct starts")
            check(not (wa / "completed").exists() and not (wa / "cooperative_cancel").exists(),
                  "A settled before shutdown")
            # This is the owning server's application shutdown, not just closing an HTTP/SSE socket.
            try:
                req_a("/shutdown", {})
                response = "acknowledged"
            except http.client.RemoteDisconnected:
                # HTTP listener can close before the final response flushes. Exit status still checked.
                response = "remote_disconnected"
            check(pa.wait(timeout=5) == 0, "Core A failed to exit normally")
            gone = {k: bool(poll.poll(1400)) for k, poll in fa.items()}
            cooperative_a = (wa / "cooperative_cancel").exists()
            if cooperative_a:
                check(json.loads((wa / "cooperative_cancel").read_text()) == ia, "wrong cancel marker")
            check(not (wa / "completed").exists(), "A returned normal task output without release")
            finished = events(wa.parent / "owner.jsonl", "SubagentFinished")
            check(not (wb / "cooperative_cancel").exists() and pb.poll() is None
                  and all(not p.poll(0) for p in fb.values()), "A shutdown stopped B")
            peer, = send_b("fixture list")["agents"]
            check(peer["status"] == "running" and peer["path"] == first_b["path"]
                  and peer["generation"] == first_b["generation"], "wrong isolated B after A shutdown")
            (wb / "release").touch()
            result = send_b("fixture wait")
            b, = result["agents"]
            check(result["timed_out"] is False and b["status"] == "completed"
                  and b["summary"] == "finished after explicit release", "B was not a normal completion")
            check(json.loads((wb / "completed").read_text()) == ib and not (wb / "cooperative_cancel").exists(),
                  "wrong B marker")
            try:
                req_b("/shutdown", {})
            except http.client.RemoteDisconnected:
                pass
            check(pb.wait(timeout=5) == 0, "Core B failed to exit normally")
            # Safety cleanup: if A left its Workflow worker behind, only the fixed sentinel in its scratch is released.
            (wa / "release").touch()
            a_after_release = {k: bool(poll.poll(1000)) for k, poll in fa.items()}
            check(all(a_after_release.values()), "fixture process leaked after local cleanup")
            check(all(gone.values()), "A private process was still running before fixture cleanup")
            return {"core_tree": TREE, "inputs_sha256": PINS, "two_separate_cores_profiles_and_workdirs": True,
                    "parent_requests_completed_with_detached_children_running": True, "shutdown_http_response": response,
                    "a_clean_core_exit": True, "a_exit_within_1400ms_poll_per_child": gone,
                    "a_cooperative_cancel_observed_before_fixture_cleanup": cooperative_a,
                    "a_parent_subagent_finished_statuses": [e["status"] for e in finished],
                    "a_regular_completion_before_cleanup": False, "b_alive_and_running_during_a_shutdown": True,
                    "b_regular_completion_after_release": True, "b_clean_core_exit": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("cli", "storage", "reference", "core-source", "scratch"):
        parser.add_argument("--" + key, required=True, type=Path)
    print(json.dumps(verify(parser.parse_args()), indent=2))
