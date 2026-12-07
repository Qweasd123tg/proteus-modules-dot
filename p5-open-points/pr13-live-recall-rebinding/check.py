"""Exact native Core: first old recall after a live, selected profile reload."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import sqlite3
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

HERE = Path(__file__).resolve().parent
TREE = "b657aa95ab8ef9e92f8a7f65aa19925a17960733"
UPSTREAM_BASE = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
PINS = {
    "cli": "ffa487ec763dea94d6c85404d5e4c4eaa527beb3d4a1b3a1370d1fe9174d9d52",
    "memory": "f3a16460d2e5441b092285c1b6855ee500243c1bb981388ff0fe022a737daf8a",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
}
HELPER_PIN = "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
FLOOR = 2**31
MIN_FREE = {"workspace": float("inf"), "tmp": float("inf")}


def check_disk(scratch=HERE):
    for label, path in (("workspace", scratch), ("tmp", "/tmp")):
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
    parser.add_argument("--scratch", required=True, type=Path, help="new isolated output directory")
    a = parser.parse_args()
    output = a.scratch.absolute()
    assert output.parent.is_dir() and not output.exists() and not output.is_symlink()
    receipt = json.loads(a.build_receipt.read_text())
    assert (receipt["tree"], receipt["core_commit"], receipt["elf_sha256"]) == (
        TREE, UPSTREAM_BASE, PINS["cli"])
    pinned_paths = {name: getattr(a, name).resolve(strict=True) for name in PINS}
    for name, path in pinned_paths.items():
        assert PINS[name] == sha_file(path), name
    helper = subprocess.check_output([
        "git", "-C", str(a.core_source.resolve(strict=True)), "show",
        TREE + ":examples/modules/component_runtime.py",
    ])
    assert sha(helper) == HELPER_PIN
    return output, pinned_paths, helper


@contextmanager
def instance(root, cli, label, profile):
    check_disk(root)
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
                check_disk(root)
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

            @contextmanager
            def subscribe(path):
                con = http.client.HTTPConnection(address.hostname, address.port, timeout=16)
                try:
                    con.request("GET", path, headers={"Authorization": f"Bearer {token}"})
                    stream = con.getresponse()
                    assert stream.status == 200 and stream.readline() == b": connected\n"
                    def next_reload():
                        until = time.monotonic() + 14
                        while time.monotonic() < until:
                            check_disk(root)
                            line = stream.readline(1 << 20)
                            assert line, "SSE stream closed before reload"
                            if line.startswith(b"data: "):
                                envelope = json.loads(line[6:])
                                event = envelope.get("event", {})
                                if event.get("type") == "profile_reload_status":
                                    assert not event["error"], event
                                if event.get("type") == "modules_reloaded":
                                    assert event["new_epoch"] > event["old_epoch"] and "remember_fact" in event["tool_names"], event
                                    return [event["old_epoch"], event["new_epoch"]]
                        raise AssertionError("no profile reload event")
                    yield next_reload
                finally:
                    con.close()

            yield ask, subscribe, proc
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


def run():
    check_disk()
    root,bins,helper = paths()
    check_disk(root.parent)
    root.mkdir(mode=0o700)
    (root / "component_runtime.py").write_bytes(helper)
    witness = HERE / "witness.py"
    shutil.copyfile(witness,root / witness.name)
    profile=root/"profile.json"
    db=root/".proteus/memory.sqlite"
    def primary(name,exports):
        return {"command":str(bins[name]),"exports":{slot:{mid:{}} for slot,mid in exports}}
    cfg={"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
         "tools":{"enabled":["remember_fact"]},"modules":{"workflow":"state_fixture","policy":"ask_write","context":"simple","session_storage":"jsonl"},
         "components":{"driver":{"command":"/usr/bin/python3","args":["-B",str(root/witness.name)],"exports":{"workflow":{"state_fixture":{}}}},
                       "ref":primary("reference",[("policy","ask_write"),("context","simple"),("model","fake")]),
                       "storage":primary("storage",[("session_storage","jsonl")]),
                       "memory":primary("memory",[("tool","sqlite_memory"),("context_provider","sqlite_memory")])|{"cwd":str(root)}},
         "module_config":{"policy":{"ask_write":{"allow":["remember_fact"],"ask_before":[]}},
                          "model":{"fake":{"implementation":"fake"}},"context":{"simple":{"memory_provider":"sqlite_memory","max_search_results":0}}}}
    original=canon(cfg)
    profile.write_bytes(original)
    marker="matrix941af5a294ac0c5d"

    def suffix(session):
        return "?"+urllib.parse.urlencode({"session_dir":session})

    def atomically_replace(body):
        pending=root/"next-profile.json"
        pending.write_bytes(body)
        pending.replace(profile)

    def memory_snapshot(ask,session):
        v=ask("GET","/config/builder"+suffix(session))
        module,=[p for p in v["plugins"] if p["id"]=="memory"]
        return (sorted((e["slot"],e["id"]) for e in module["exports"]),
                v["module_config"]["context"]["simple"].get("memory_provider"))

    def send(ask,session,text,label):
        answer=ask("POST","/request"+suffix(session),{"id":label,"type":"send","text":text})
        assert answer["ok"],answer
        text=answer["output"]["text"]
        assert text.startswith("WITNESS "),text
        result=json.loads(text[8:])
        return sorted(result,key=lambda row:row["content"]) if isinstance(result,list) else result

    def expected(*labels):
        return [{"content":marker+" "+x,"source":"memory:fact","metadata":{"scope":"fixture"}} for x in labels]

    version=[]
    with instance(root,bins["cli"],"live",profile) as (ask,subscribe,proc):
        session=ask("POST","/new-session",{"id":"fixture"})["output"]["session_dir"]
        assert send(ask,session,"store "+marker+" A1","seed")=={"write":True}
        initial=sha_file(db)
        both=([("context_provider","sqlite_memory"),("tool","sqlite_memory")],"sqlite_memory")
        writer=([("tool","sqlite_memory")],None)
        assert memory_snapshot(ask,session)==both
        with subscribe("/events"+suffix(session)) as next_reload, ThreadPoolExecutor(max_workers=1) as cohort:
            (root/"arm").touch()
            old=cohort.submit(send,ask,session,marker,"old-turn")
            try:
                until=time.monotonic()+8
                while not (root/"entered").exists():
                    assert time.monotonic()<until and not old.done(), old.result() if old.done() else "old workflow did not reach barrier"
                    time.sleep(.02)
                assert not (root/"dispatch-after-release").exists()
                del cfg["components"]["memory"]["exports"]["context_provider"]
                del cfg["module_config"]["context"]["simple"]["memory_provider"]
                atomically_replace(canon(cfg))
                version.append(next_reload())
                assert proc.poll() is None and not old.done() and not (root/"dispatch-after-release").exists()
            finally:
                (root/"release").touch()
            assert old.result(timeout=10)==expected("A1") and (root/"dispatch-after-release").is_file()
            assert memory_snapshot(ask,session)==writer
            assert send(ask,session,marker,"new-turn")==[] and sha_file(db)==initial
            assert send(ask,session,"store "+marker+" A2","write-without-reader")=={"write":True}
            with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as conn:
                assert conn.execute("SELECT content FROM memory_items ORDER BY id").fetchall()==[(marker+" A1",),(marker+" A2",)]
            current=sha_file(db)
            assert send(ask,session,marker,"still-no-reader")==[] and sha_file(db)==current
            atomically_replace(original)
            version.append(next_reload())
            assert version[0][1]==version[1][0],version
            assert memory_snapshot(ask,session)==both
            assert send(ask,session,marker,"restored")==expected("A1","A2") and sha_file(db)==current
            assert proc.poll() is None

    report={"core_candidate_tree":TREE,"core_upstream_base_commit":UPSTREAM_BASE,"memory_worker_tree":"514a470985cd13473e3a8b7d5d915c087f1f8f01",
            "sha256":PINS|{"runtime":HELPER_PIN,"witness":sha_file(witness)},
            "reload_epochs":version,"first_old_recall_invoked_only_after_reload":True,
            "old_observed":["A1"],"new_observed":[],"writer_continued":["A1","A2"],
            "restored_observed":["A1","A2"],"only_writes_changed_db_bytes":True,
            "one_core_pid_and_session":True,"exit_code":0,"minimum_sampled_free_bytes":MIN_FREE}
    (root/"result.json").write_bytes(canon(report))
    print(json.dumps(report,indent=2))

if __name__ == "__main__":
    run()
