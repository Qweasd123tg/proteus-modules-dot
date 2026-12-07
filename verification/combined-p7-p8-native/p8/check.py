"""P8: actual read/execution compatibility of /remember; no builds or external services."""
import argparse
import os
import time
from contextlib import contextmanager
import hashlib
import http.client
import json
from pathlib import Path
import secrets
import select
import shutil
import subprocess
import urllib.parse
import tomllib
import copy

HERE = Path(__file__).resolve().parent
TREE = "b657aa95ab8ef9e92f8a7f65aa19925a17960733"
UPSTREAM_BASE = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
PINS = {
    "cli": "ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
}
PROFILE_PIN = "b346c10cfdef6957dfdbd522376a799947413a842a1e77a79bd34a0c0f405cf9"
CANDIDATE_TREES = {
    "bbe3fdffb3774256279821c3fd07d6fe783ceb9d",
}
FLOOR = 2**31
MIN_FREE = {"workspace": float("inf"), "tmp": float("inf")}


def check_disk():
    for label, path in (("workspace", HERE), ("tmp", "/tmp")):
        MIN_FREE[label] = min(MIN_FREE[label], shutil.disk_usage(path).free)
        assert MIN_FREE[label] >= FLOOR, ("disk floor reached", label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def canon(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def paths():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*PINS, "build-receipt", "core-source"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--run", required=True, help="new isolated directory name next to check.py")
    parser.add_argument("--expect-filtered", action="store_true", help="candidate, not the baseline")
    a = parser.parse_args()
    assert a.run not in ("", ".", "..") and Path(a.run).name == a.run
    receipt = json.loads(a.build_receipt.read_text())
    tree = receipt["tree"]
    if a.expect_filtered:
        assert tree in CANDIDATE_TREES, tree
    else:
        assert (tree, receipt["core_commit"], receipt["elf_sha256"]) == (
            TREE, UPSTREAM_BASE, PINS["cli"])
    pinned_paths = {name: getattr(a, name).resolve(strict=True) for name in PINS}
    pins = {**PINS, "cli": receipt["elf_sha256"]}
    for name, path in pinned_paths.items():
        assert pins[name] == sha_file(path), name
    cfg = subprocess.check_output(["git", "-C", str(a.core_source.resolve(strict=True)), "show",
        tree + ":examples/configs/proteus.one-component.example.toml"])
    assert sha(cfg) == PROFILE_PIN
    assert receipt["core_commit"] == UPSTREAM_BASE
    return HERE / a.run, pinned_paths, tomllib.loads(cfg.decode()), receipt, pins, a.expect_filtered


@contextmanager
def instance(root, cli, label, profile):
    check_disk()
    token = secrets.token_hex(24)
    env = {k: str(root) for k in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
                                 "XDG_STATE_HOME", "TMPDIR", "PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin", LANG="C", TZ="UTC")
    args = [str(cli), "--config", str(profile), "--cwd", str(root), "--new-session",
            "server", "http", "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    with (root / (label + "-stderr.log")).open("wb") as stderr, subprocess.Popen(
            args, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=stderr,
    ) as proc:
        try:
            assert select.select([proc.stdout], [], [], 12)[0], ("no readiness", label)
            ready = json.loads(proc.stdout.readline())
            address = urllib.parse.urlsplit(ready["origin"])
            assert ready["type"] == "http_ready" and address.hostname == "127.0.0.1"

            def ask(method, path, body=None, expected=200):
                check_disk()
                con = http.client.HTTPConnection(address.hostname, address.port, timeout=15)
                try:
                    con.request(method, path, body=None if body is None else json.dumps(body),
                                headers={"Content-Type": "application/json",
                                         "Authorization": f"Bearer {token}"})
                    response = con.getresponse()
                    data = response.read(2**21)
                    assert response.status == expected, (label, method, path, response.status, data)
                    return json.loads(data)
                finally:
                    con.close()

            yield ask
            stop = ask("POST", "/request", {"type": "shutdown", "id": "stop"})
            assert stop["ok"] and proc.wait(timeout=8) == 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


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





def validation(root, cfg, bins, transport, installed, expect_filtered):
    root.mkdir()
    text = "P8 fixture: same ordinary accepted fact."
    profile = root / "profile.json"
    profile.write_bytes(canon(cfg))

    def compare(call, session):
        assert session.is_relative_to(root) and not session.is_dir()
        cfg_actual = call("config_summary", "cfg")["output"]
        registered = {row["name"] for row in cfg_actual["registered_tools"]}
        assert ("remember_fact" in registered) == installed
        listed = call("command_catalog", "list")
        names = [row["name"] for row in listed["output"]]
        assert {"help", "history", "model"} <= set(names)
        helped = call("execute_command", "help", text="/help")
        assert "/history " in helped["output"]["text"]
        advertised = "remember" in names
        help_advertised = "/remember " in helped["output"]["text"]
        assert not list(root.rglob("journal.jsonl"))
        expected = installed or not expect_filtered
        assert advertised == expected and help_advertised == expected
        first = call("execute_command", "slash", text="/remember fact " + text)
        assert first["ok"] == installed, first
        old_text = "P8 fixture: legacy direct preference."
        direct = call("remember", "old-remember", kind="preference", content=old_text)
        assert direct["ok"] == installed, direct
        journal = session / "journal.jsonl"
        frozen = journal.read_bytes()
        facts = [json.loads(line) for line in frozen.splitlines()]
        assert facts and not any(f["kind"] == "model_request_recorded" or f["turn_id"] is not None for f in facts)
        reads = call("history_summary","no-conversation")
        assert reads["output"]["messages"] == 0 and journal.read_bytes() == frozen
        if installed:
            assert text in first["output"]["text"], first
            memory = [(f.relative_to(root).as_posix(), f.read_text()) for f in root.rglob("p4-memory.jsonl")]
            assert direct["output"]["kind"] == "preference" and direct["output"]["content"] == old_text, direct
            assert len(memory) == 1, memory
            stored = [json.loads(line) for line in memory[0][1].splitlines() if line]
            assert len(stored) == 2, stored
            assert [(x["kind"],x["content"]) for x in stored] == [("fact",text),("preference",old_text)], stored
        else:
            assert first["error"] == direct["error"] == "remember_fact failed: unknown tool: remember_fact", (first, direct)
            assert not list(root.rglob("p4-memory.jsonl"))
        return {"advertised_in_catalog":advertised, "advertised_in_help":help_advertised,
                "remember_fact_registered":installed, "slash_ok":first["ok"],
                "legacy_direct_ok":direct["ok"],
                "failure":None if installed else first["error"],"stored_fixture_items":2*int(installed),
                "conversation_messages":reads["output"]["messages"], "discovery_created_journal":False, "operation_usage_model_requests":0, "history_read_wrote_journal":False}

    if transport == "http":
        with instance(root, bins["cli"], transport, profile) as ask:
            session = ask("GET", "/bootstrap").get("session_dir")
            if not session:
                session = ask("POST","/new-session",{"id":"fresh"})["output"]["session_dir"]
            query = "?" + urllib.parse.urlencode({"session_dir":session})
            local = ask("GET","/config/local"+query)
            assert ("remember_fact" in {row["name"] for row in local["registered_tools"]}) == installed
            def call(op, rid, **kw):
                response = ask("POST","/request"+query,{"type":op,"id":rid,**kw})
                assert response["id"] == rid and response["type"]=="response"
                return response
            return compare(call, Path(session))
    with start(bins["cli"], root, profile, transport, ["--new-session"]) as peer:
        peer.event("session_snapshot")
        peer.send("config_summary", "startup")
        session = Path(peer.need("startup")["session_dir"])
        def call(op, rid, **kw):
            check_disk()
            peer.send(op, rid, **kw)
            return peer.response(rid)
        evidence = compare(call, session)
        peer.stop()
        return evidence


def reserved_duplicate(root, absent_cfg, bins, transport):
    # A valid prompt command definition with the reserved service name must
    # not become selectable merely because the memory module is missing.
    check_disk()
    root.mkdir()
    cfg = copy.deepcopy(absent_cfg)
    cfg["commands"] = {"remember":{"description":"Fixed duplicate-name control", "prompt":"Inert text"}}
    profile = root / "profile.json"
    profile.write_bytes(canon(cfg))
    env = {key: str(root) for key in ("HOME","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME",
                                     "XDG_STATE_HOME","TMPDIR","PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin", LANG="C", TZ="UTC")
    command = [str(bins["cli"]), "--config", str(profile), "--cwd", str(root),
               "--new-session","server",transport]
    if transport == "http":
        command += ["--host","127.0.0.1","--port","0","--token",secrets.token_hex(24),"--ready-stdout"]
    completed = subprocess.run(command,cwd=root,env=env,stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15,check=False)
    assert completed.returncode != 0, completed
    assert b"duplicate command: /remember" in completed.stderr, completed
    assert b"http_ready" not in completed.stdout and b"session_snapshot" not in completed.stdout, completed
    assert not list(root.rglob("journal.jsonl")) and not list(root.rglob("p4-memory.jsonl"))
    check_disk()
    return {"exit_nonzero": True, "error": "duplicate command: /remember",
            "endpoint_started":False,"journal_created":False,"memory_file_created":False}


def main():
    check_disk()
    root, bins, raw, receipt, pins, expect_filtered = paths()
    root.mkdir(mode=0o700)
    raw.pop("instructions")
    raw["components"]["reference-agent"]["command"] = str(bins["reference"])
    raw["components"]["session-storage"]["command"] = str(bins["storage"])
    absent = copy.deepcopy(raw)
    for slot in ("tool","context_provider"):
        absent["components"]["reference-agent"]["exports"][slot].pop("jsonl_memory")
        absent["module_config"][slot].pop("jsonl_memory")
    absent["module_config"]["context"]["simple"].pop("memory_provider")
    absent["tools"]["enabled"] = [x for x in raw["tools"]["enabled"] if x not in {"remember_fact","recall_memory"}]
    keys = ("stdio","http")
    results = {k: {name:validation(root/(k+"-"+name), cfg, bins, k, ok, expect_filtered) for name,cfg,ok in (("absent",absent,False),("present",raw,True))} for k in keys}
    assert results["stdio"] == results["http"]
    duplicates = {k:reserved_duplicate(root/(k+"-duplicate"),absent,bins,k) for k in keys}
    assert duplicates["stdio"] == duplicates["http"]
    check_disk()
    proof = {"result": "candidate_pass" if expect_filtered else "baseline_mismatch_confirmed",
             "core_tree": receipt["tree"], "upstream_core_commit": receipt["core_commit"], "elf_sha256": pins,
             "cases":results,"reserved_name_controls":duplicates,"workspace_disk_minimum_free":MIN_FREE["workspace"],"tmp_disk_minimum_free":MIN_FREE["tmp"]}
    (root/"verification.json").write_bytes(canon(proof))
    print(json.dumps(proof))

if __name__ == "__main__":
    main()
