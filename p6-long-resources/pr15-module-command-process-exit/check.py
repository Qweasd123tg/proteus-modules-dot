#!/usr/bin/env python3
"""Exercise synthetic module-command shutdown and recovery on a real stdio Core."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time
import tomllib

TREE = "b657aa95ab8ef9e92f8a7f65aa19925a17960733"
EXE = {
    "cli": "ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
}
SOURCES = {
    "crates/proteus-core/tests/fixtures/process_commands.py": "7892e9b9b50307d8ffcebb79e537849522453b2ff16ad7e0eea4ec6c5645ffe7",
    "examples/modules/component_runtime.py": "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
    "examples/configs/proteus.one-component.example.toml": "b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9",
}

def check(condition, message):
    if not condition:
        raise RuntimeError(message)

def report(kind, **fields):
    print(json.dumps({"phase": kind, **fields}, sort_keys=True), flush=True)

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



def approved(peer, id_, args):
    peer.send("execute_command", id_, text="/probe " + args)
    ask = peer.event("approval_requested")["request"]
    check(ask["call"]["name"] == "probe_command" and
          ask["call"]["args"] == {"arguments": args}, "unexpected interrupted fixture call")
    peer.send("approval", id_ + "-approval", approval_id=ask["approval_id"], approved=True, cache="none")
    peer.need(id_ + "-approval")
    return peer.response(id_)

def run(a, work, sources):
    fixture_name, helper_name, config_name = SOURCES
    worker = work / fixture_name
    helper = work / helper_name
    for path in (worker, helper):
        path.parent.mkdir(parents=True, exist_ok=True)
    helper.write_bytes(sources[helper_name])
    # Fault injection in this test's own local fake executable only. Record
    # admitted calls, then exit before reporting the first result.
    original = sources[fixture_name].decode()
    needle = '    if params["call"]["args"]["arguments"] == "wait":'
    check(original.count(needle) == 1, "fixture no longer matches known source")
    insert = r"""    args = params["call"]["args"]["arguments"]
    with Path(params["cwd"], "command-invocation-audit").open("a") as ledger:
        ledger.write(args + "\n")
    if args == "simulated-exit":
        import os
        os._exit(24)
"""
    modified = original.replace(needle, insert + needle)
    compile(modified, "synthetic-command-fixture", "exec")
    worker.write_text(modified)
    cfg = tomllib.loads(sources[config_name].decode())
    cfg.pop("instructions", None)
    cfg["components"]["reference-agent"]["command"] = str(a.reference)
    cfg["components"]["session-storage"]["command"] = str(a.storage)
    cfg["components"]["command-probe"] = {
        "command": "/usr/bin/python3", "args": ["-B", str(worker)],
        "exports": {"tool": {"probe.commands": {}}, "policy": {"probe.policy": {}}},
    }
    cfg["modules"]["policy"] = "probe.policy"
    cfg["modules"]["hooks"] = []
    cfg["tools"]["enabled"] = ["probe_command"]
    profile = work / "profile.json"
    profile.write_text(json.dumps(cfg))
    before = profile.read_bytes()
    audit = work / "command-invocation-audit"
    with start(a.cli, work, profile, "fault-test", ["--new-session"]) as peer:
        origin = peer.event("session_snapshot")["snapshot"]
        peer.send("config_summary", "first-config")
        session = Path(peer.need("first-config")["session_dir"])
        check(session.is_relative_to(work), "session outside test root")
        fail = approved(peer, "failing-command", "simulated-exit")
        check(fail["ok"] is False and fail.get("error"), "missing expected terminal error")
        check(audit.read_text().splitlines() == ["simulated-exit"], "failed invocation was repeated")
        good = approved(peer, "recovered-command", "normal-after-exit")
        check(good["ok"] and good["output"]["kind"] == "display", "next command did not run")
        view = json.loads(good["output"]["text"])
        check(view["session_id"] == origin["session_id"], "normal command moved sessions")
        check(view["conversation"]["messages"] == [], "module command generated chat messages")
        check(audit.read_text().splitlines() == ["simulated-exit", "normal-after-exit"],
              "wrong count or order of synthetic worker calls")
        peer.stop()
    journal = session / "journal.jsonl"
    frozen = journal.read_bytes()
    items = [json.loads(x) for x in frozen.splitlines() if x]
    check(not any(x["kind"] in ("turn_opened", "model_request_recorded") for x in items),
          "module commands unexpectedly opened a chat/model request")
    with start(a.cli, work, profile, "cold", ["--resume-session", str(session)]) as peer:
        cold = peer.event("session_snapshot")["snapshot"]
        check(cold["session_id"] == origin["session_id"], "cold session changed ID")
        peer.send("history_summary", "cold-history")
        check(peer.need("cold-history")["messages"] == 0, "no-chat commands showed as chat rows")
        peer.stop()
    check(journal.read_bytes() == frozen and profile.read_bytes() == before, "cold read changed files")
    return {"result": "pass", "core_tree": TREE, "executables_sha256": EXE, "sources_sha256": SOURCES,
            "synthetic_process_exit_returns_failure": True, "failed_call_invocations": 1,
            "next_command_on_same_session_succeeds": True, "cold_read_keeps_empty_chat": True,
            "no_model_request_or_turn": True, "cold_history_kept_journal": True}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in (*EXE, "core-source", "scratch"):
        p.add_argument("--"+key, type=Path, required=True)
    a = p.parse_args()
    a.scratch = a.scratch.resolve(strict=True)
    check(shutil.disk_usage(a.scratch).free >= (2 << 30) + (45 << 20), "scratch too small")
    check(shutil.disk_usage("/tmp").free >= 2 << 30, "temporary filesystem below floor")
    for k, expected in EXE.items():
        x = getattr(a, k).resolve(strict=True)
        with x.open("rb") as f:
            check(hashlib.file_digest(f, "sha256").hexdigest() == expected, f"wrong {k} binary")
        setattr(a, k, x)
    sources = {}
    for key, expected in SOURCES.items():
        data = subprocess.check_output(["git", "-C", str(a.core_source), "cat-file", "blob", TREE+":"+key],
                                       env={"PATH":"/usr/bin:/bin", "GIT_NO_LAZY_FETCH":"1",
                                            "GIT_CONFIG_NOSYSTEM":"1", "GIT_CONFIG_GLOBAL":"/dev/null"}, timeout=10)
        check(hashlib.sha256(data).hexdigest() == expected, f"wrong {key} content")
        sources[key] = data
    with tempfile.TemporaryDirectory(dir=a.scratch, prefix="command-exit.") as td:
        proof = run(a, Path(td), sources)
    print(json.dumps(proof, indent=2))

if __name__ == "__main__":
    main()
