#!/usr/bin/env python3
"""Test-only: a single operator-managed cold replacement of a fixed counter."""
import argparse
from contextlib import closing, contextmanager, ExitStack
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import sqlite3
import subprocess
import tempfile
import time
import tomllib

TREE = "1c938bd2da38d3995ad31fe9306df8b72bbe460b"
PACKAGE = "proteus-example-stateful-counter"
INPUTS = {
    "cli": "dfb18848808f2bd19347c79bc935483134cd9b7b79458b0490ba9f5dac158c37",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "workflow": "f33541ee14afc14ad8e40d3f6ccb74134c988a091ae2de0135f4ee065e69da8b",
}
STAGE = {
    "newer": ("23eee76123d983878cd33f4b7860ca7ebf4b15796fb2a1a67bb698cb955a219f",
              "ba192077c19e5fa12a70655374a24a4bb982f9424068cda8b01347ac78db2270", "b657bfd7cbf9f11ad3853893392ffa1afe95f492"),
    "older": ("0374a236a80c4fbe688e6a8a6a3fa34976d00f465095ca94e0b62d7de27de0f5",
              "55e9272e7912d8dde5c17f7a579858dd27f30e8bedb3a3ce95f1273dd7a62503", "63f8571997f0b1525826fe1223a58b457f1d8218"),
}
OP = "0"*31 + "1"
CALL_TEXT = "apply first synthetic change"
READ_TEXT = "read synthetic counter"
EXPECTED = {"revision": 1, "value": 5}


def check(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def report(kind, **fields):
    print(json.dumps({"phase": kind, **fields}, sort_keys=True), flush=True)


def load_inputs(args):
    paths = {k: getattr(args, k).resolve(strict=True) for k in INPUTS}
    for k, path in paths.items():
        check(path.is_file() and sha(path) == INPUTS[k], f"mismatched pinned input: {k}")
    package_paths, manifests = {}, {}
    for k, (manifest_sha, binary_sha, _) in STAGE.items():
        root = getattr(args, k + "_stage").resolve(strict=True)
        meta = (root / "share/modules" / PACKAGE / "module.json").resolve(strict=True)
        check(meta.is_relative_to(root) and sha(meta) == manifest_sha, f"wrong {k} package manifest")
        m = json.loads(meta.read_bytes())
        rel_command = Path("bin") / PACKAGE
        check(m["id"] == PACKAGE and m["command"] == [str(rel_command)] and m["sha256"] == binary_sha,
              f"wrong {k} pinned command")
        exe = (root / rel_command).resolve(strict=True)
        check(exe.is_relative_to(root) and sha(exe) == binary_sha, f"wrong {k} package binary")
        package_paths[k], manifests[k] = exe, m
    check(manifests["older"] == {**manifests["newer"], "sha256": STAGE["older"][1]}, "not the same manifest contract")
    return paths, package_paths, manifests["newer"]["exports"]


def blob(repo, work, path):
    return subprocess.check_output(
        ["/usr/bin/git", "--no-pager", "-C", str(repo), "cat-file", "blob", TREE + ":" + path],
        env={"PATH": "/usr/bin:/bin", "LANG": "C", "HOME": str(work), "GIT_CONFIG_NOSYSTEM": "1",
             "GIT_NO_LAZY_FETCH": "1"}, cwd=work, timeout=5,
    )


class Peer:
    def __init__(self, proc, pipe):
        self.proc, self.pipe = proc, pipe
        self.buffer, self.past = b"", []

    def send(self, msg_type, rid, **data):
        payload = json.dumps({"type": msg_type, "id": rid, **data}) + "\n"
        self.proc.stdin.write(payload.encode())

    def next(self, deadline):
        while b"\n" not in self.buffer:
            remain = deadline - time.monotonic()
            check(remain > 0 and select.select([self.pipe], [], [], remain)[0], "stdio timeout")
            more = os.read(self.pipe, 65536)
            check(more, f"stdio EOF (exit={self.proc.poll()})")
            self.buffer += more
            check(len(self.buffer) < 4 << 20, "oversized stdio output")
        raw, self.buffer = self.buffer.split(b"\n", 1)
        return json.loads(raw)

    def wait_for(self, matches):
        for index, item in enumerate(self.past):
            if matches(item):
                return self.past.pop(index)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            item = self.next(deadline)
            if matches(item):
                return item
            check(len(self.past) < 1000, "unexpected excessive waiting events")
            self.past.append(item)
        raise RuntimeError("expected stdio condition never arrived")

    def response(self, rid):
        return self.wait_for(lambda value: value.get("type") == "response" and value.get("id") == rid)

    def event(self, name):
        return self.wait_for(lambda value: value.get("type") == "event" and value.get("event", {}).get("type") == name)["event"]

    def need(self, rid):
        ans = self.response(rid)
        check(ans.get("ok") is True, f"{rid} failed: {ans}")
        return ans.get("output")

    def stop(self):
        self.send("shutdown", "stop")
        self.need("stop")
        check(self.proc.wait(timeout=15) == 0, "Core did not exit cleanly")
        self.proc.stdin.close()
        check(select.select([self.pipe], [], [], 5)[0], "stdio remained open after Core exited")
        remaining = self.buffer + os.read(self.pipe, 4096)
        check(len(remaining) < 4096 and select.select([self.pipe], [], [], 1)[0]
              and os.read(self.pipe, 4096) == b"", "missing stdout EOF")
        check(all(json.loads(line).get("type") == "event" for line in remaining.splitlines()),
              "unexpected response after shutdown")


@contextmanager
def start(cli, work, profile, label, selector):
    env = {key: str(work) for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
                                      "XDG_STATE_HOME", "TMPDIR", "PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin", LANG="C", TZ="UTC")
    with (work / f"{label}-stderr.log").open("wb") as stderr:
        proc = subprocess.Popen([str(cli), "--config", str(profile), "--cwd", str(work),
                                 *selector, "server", "stdio"], cwd=work, env=env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr, bufsize=0)
        try:
            yield Peer(proc, proc.stdout.fileno())
        except Exception:
            report("stderr", role=label, tail=(work / f"{label}-stderr.log").read_text(errors="replace")[-2400:])
            raise
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
            proc.stdout.close()
            proc.stdin.close()


def children(pid):
    queue, out = [pid], set()
    while queue:
        parent = queue.pop()
        selected = subprocess.run(
            ["/usr/bin/ps", "-o", "pid=", "--ppid", str(parent)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env={"PATH": "/usr/bin:/bin", "LANG": "C"}, timeout=5,
        )
        check(selected.returncode in (0, 1) and not selected.stderr,
              "could not inspect owned process descendants")
        for child in map(int, selected.stdout.split()):
            if child not in out:
                out.add(child)
                queue.append(child)
    return out


def matching_children(pid, executable):
    target = executable.stat()
    selected = []
    for child in children(pid):
        try:
            image = Path(f"/proc/{child}/exe").stat()
        except (FileNotFoundError, ProcessLookupError):
            continue
        if (target.st_dev, target.st_ino) == (image.st_dev, image.st_ino):
            selected.append(child)
    return sorted(selected)


def pin_child(peer, worker, stack):
    pids = matching_children(peer.proc.pid, worker)
    check(len(pids) == 1, f"expected one worker of selected ELF, got {pids}")
    fd = os.pidfd_open(pids[0])
    stack.callback(os.close, fd)
    check(pids[0] in matching_children(peer.proc.pid, worker) and not select.select([fd], [], [], 0)[0],
          "counter process exited before confirmed observation")
    return fd


def check_counter(peer, request):
    output = peer.need(request)
    check(output["text"].startswith("COUNTER "), f"not the deterministic counter: {output}")
    check(json.loads(output["text"].removeprefix("COUNTER ")) == EXPECTED, f"bad counter result: {output}")


def wait_approval(peer):
    ask = peer.event("approval_requested")["request"]
    check(ask["call"]["name"] == "counter_bump" and
          ask["call"]["args"] == {"operation": OP, "expected": 0, "delta": 5}, "unexpected approval")
    return ask["approval_id"]


def approve(peer, id_):
    peer.send("approval", "approve", approval_id=id_, approved=True, cache="none")
    peer.need("approve")


def inspect_receipt(db):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        check(conn.execute("PRAGMA user_version").fetchone() == (1,), "unexpected storage format")
        check(conn.execute("PRAGMA application_id").fetchone() == (0x50435431,), "wrong SQLite app")
        check(conn.execute("SELECT owner, revision, val FROM state").fetchall() == [("alpha", 1, 5)], "wrong state")
        rows = conn.execute("SELECT op, expected, delta, value FROM receipts").fetchall()
        check(rows == [(OP, 0, 5, 5)], "unexpected durable receipt or count")
    return sha(db)


def history_prefix(path):
    return path.read_bytes().splitlines(keepends=True)


def run(work, repo, local, workers, exports):
    profile = work / "profile.json"
    db = work / "counter-v1.sqlite"
    fixture = work / "workflow"
    fixture.mkdir()
    runner = blob(repo, work, "examples/modules/component_runtime.py")
    check(hashlib.sha256(runner).hexdigest() == "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
          "workflow runtime fixture changed")
    (fixture / "component_runtime.py").write_bytes(runner)
    workflow = fixture / "fixture-workflow.py"
    shutil.copyfile(local["workflow"], workflow)
    template = blob(repo, work, "examples/configs/proteus.one-component.example.toml")
    check(hashlib.sha256(template).hexdigest() == "b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9",
          "reference config fixture changed")
    cfg = tomllib.loads(template.decode())
    cfg.pop("instructions", None)
    cfg["modules"].update(workflow="state_fixture", policy="ask_write", hooks=[])
    cfg["components"]["reference-agent"]["command"] = str(local["reference"])
    cfg["components"]["reference-agent"]["exports"]["policy"] = {"ask_write": {}}
    cfg["components"]["session-storage"]["command"] = str(local["storage"])
    cfg["components"]["fixture-workflow"] = {"command": "/usr/bin/python3", "args": ["-B", str(workflow)],
                                              "exports": {"workflow": {"state_fixture": {}}}}
    cfg["components"][PACKAGE] = {"command": str(workers["newer"]),
                                  "exports": {key: {item: {} for item in ids} for key, ids in exports.items()}}
    cfg["tools"]["enabled"] = ["counter_read", "counter_bump"]
    cfg["module_config"]["tool"]["example.counter"] = {"owner": "alpha"}
    cfg["module_config"]["policy"] = {"ask_write": {"allow": ["counter_read"], "ask_before": ["counter_bump"]}}
    profile.write_text(json.dumps(cfg, sort_keys=True))
    original = profile.read_bytes()

    with ExitStack() as pinned:
        with start(local["cli"], work, profile, "newer", ["--new-session"]) as a:
            origin = a.event("session_snapshot")["snapshot"]
            a.send("config_summary", "config-a")
            session = Path(a.need("config-a")["session_dir"])
            check(session.is_relative_to(work), "session outside private stand")
            journal = session / "journal.jsonl"
            a.send("send", "first", text=CALL_TEXT)
            first_approval = wait_approval(a)
            check(not db.exists(), "counter action ran before approval")
            held = history_prefix(journal)
            a.send("new_session", "busy")
            refused = a.response("busy")
            check(refused.get("ok") is False and "new session requires an idle session" in refused.get("error", ""),
                  f"unexpected stdio rotation outcome: {refused}")
            check(profile.read_bytes() == original and history_prefix(journal) == held and not db.exists(),
                  "rejected rotation changed profile, current journal, or counter state")
            report("refused-busy-stdio-rotation", error=refused["error"], profile_unchanged=True, journal_unchanged=True, database_absent=True)
            watch_a = pin_child(a, workers["newer"], pinned)
            approve(a, first_approval)
            check_counter(a, "first")
            check(not select.select([watch_a], [], [], 0)[0], "newer worker died before explicit shutdown")
            check(not matching_children(a.proc.pid, workers["older"]), "B unexpectedly started under A")
            a.stop()
            check(select.select([watch_a], [], [], 5)[0], "A counter did not exit")
            prior_db = inspect_receipt(db)
            prior_journal = journal.read_bytes()
            report("writer-and-worker-exited", newer_core_rc=a.proc.returncode,
                   worker_pidfd_exited=True, sqlite_sha256=prior_db, receipts=1)

        # Offline, operator-controlled replacement; no config/action request to a busy server.
        check(select.select([watch_a], [], [], 0)[0], "old worker not confirmed exited")
        new_profile = json.loads(original)
        new_profile["components"][PACKAGE]["command"] = str(workers["older"])
        temp = work / "profile.next"
        temp.write_text(json.dumps(new_profile, sort_keys=True))
        temp.replace(profile)
        check(inspect_receipt(db) == prior_db and journal.read_bytes() == prior_journal,
              "offline alias replacement altered persistent state")
        with start(local["cli"], work, profile, "older", ["--resume-session", str(session)]) as b:
            resumed = b.event("session_snapshot")["snapshot"]
            b.send("config_summary", "config-b")
            check(Path(b.need("config-b")["session_dir"]) == session and resumed["session_id"] == origin["session_id"],
                  "B did not resume the original identity")
            b.send("history_summary", "history")
            history = b.need("history")
            check(history["messages"] >= 2 and journal.read_bytes() == prior_journal, "old history not recovered read-only")
            b.send("send", "read", text=READ_TEXT)
            check_counter(b, "read")
            watch_b = pin_child(b, workers["older"], pinned)
            check(not matching_children(b.proc.pid, workers["newer"]), "A started under B")
            b.send("send", "retry", text=CALL_TEXT)
            approve(b, wait_approval(b))
            check_counter(b, "retry")
            b.stop()
            check(select.select([watch_b], [], [], 5)[0], "B counter did not exit")
            check(inspect_receipt(db) == prior_db, "cold read/retry changed SQLite bytes")
            check(journal.read_bytes().startswith(prior_journal), "previous journal prefix changed")
            report("reopened-read-and-exact-retry", same_uuid=True, old_history_messages=history["messages"],
                   older_core_rc=b.proc.returncode, worker_pidfd_exited=True, receipts=1,
                   sqlite_sha256=prior_db)
    return {"result": "pass", "core_tree": TREE, "counter_state": EXPECTED,
            "sdk_switch": [STAGE["newer"][2], STAGE["older"][2]],
            "same_session_uuid": True, "existing_history_prefix_preserved": True,
            "busy_stdio_rotation_refused_without_effect": True, "operator_only_cold_replacement": True,
            "old_core_and_counter_confirmed_exited_before_switch": True,
            "database_sha256": prior_db, "durable_receipts": 1,
            "executable_sha256": {k: INPUTS[k] for k in ("cli", "reference", "storage")},
            "worker_sha256": {k: STAGE[k][1] for k in STAGE},
            "manifest_sha256": {k: STAGE[k][0] for k in STAGE}, "workflow_sha256": INPUTS["workflow"],
            "workflow_runtime_sha256": hashlib.sha256(runner).hexdigest(),
            "reference_config_sha256": hashlib.sha256(template).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("cli", "reference", "storage", "workflow", "core-source", "newer-stage", "older-stage", "scratch"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    scratch = args.scratch.resolve(strict=True)
    repo = args.core_source.resolve(strict=True)
    check(shutil.disk_usage(scratch).free >= 2 << 30 and shutil.disk_usage("/tmp").free >= 2 << 30, "disk below 2-GiB floor")
    p, versions, exports = load_inputs(args)
    with tempfile.TemporaryDirectory(dir=scratch, prefix="cold-counter-") as path:
        result = run(Path(path), repo, p, versions, exports)
    check(shutil.disk_usage(scratch).free >= 2 << 30 and shutil.disk_usage("/tmp").free >= 2 << 30, "disk below 2-GiB floor")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
