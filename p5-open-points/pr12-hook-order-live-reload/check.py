"""Exact native Core: Hook/v8 ordering retained on old turn during reload."""
import argparse
from concurrent.futures import ThreadPoolExecutor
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
    "node": "acbe4b8d9153b841ed0697cbfc4f93e767386620edb745ab9358306c0a6f31aa",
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
    hook_source={}
    sdk_pins={
      "worker.mjs":"731299aafcb7cf2745c1d77e0da6287b2a3a79d612df3d572e32c33b84a4d4c2",
      "hooks.mjs":"692a956bd033d69d83bf40eb855ef6cc6406b3d831db58edc44fb4de0d69c94f",
      "validation.mjs":"14dd7139012f84140edff1804c2d5325d0b0c0168471c7a3d9e221b141e4149c",
    }
    for name, expected in sdk_pins.items():
        text=subprocess.check_output(["git","-C",str(a.core_source),"show",
                    TREE+":examples/modules/hook-process/"+name])
        assert sha(text)==expected, name
        hook_source[name]=text
    return output, pinned_paths, helper, hook_source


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
                                    assert event["new_epoch"] > event["old_epoch"], event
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
    root,bins,helper,hook_source = paths()
    check_disk(root.parent)
    root.mkdir(mode=0o700)
    (root/"component_runtime.py").write_bytes(helper)
    for name,text in hook_source.items():
        (root/name).write_bytes(text)
    witness=HERE/"witness.py"
    settled=HERE/"settled.mjs"
    for local in (witness,settled):
        shutil.copyfile(local,root/local.name)

    def component(binname, exports):
        return {"command":str(bins[binname]),"exports":{slot:{mid:{}} for slot,mid in exports}}
    z,a,x="z-ordered","a-ordered","muted"
    original=[z,a,x]
    inverted=[a,z,x]
    cfg={"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
         "tools":{"enabled":[]},"modules":{"workflow":"state_fixture","policy":"ask_write","session_storage":"jsonl",
                    "hooks":original,"hook_events":{z:["turn_settled"],a:["turn_settled"],x:[]}},
         "components":{
             "driver":{"command":"/usr/bin/python3","args":["-B",str(root/witness.name)],"exports":{"workflow":{"state_fixture":{}}}},
             "ref":component("reference",[("policy","ask_write"),("model","fake")]),
             "storage":component("storage",[("session_storage","jsonl")]),
             "observer-sdk":{"command":str(bins["node"]),"args":[str(root/"worker.mjs")],
                             "exports":{"hook":{name:{} for name in original}}},
         },
         "module_config":{"model":{"fake":{"implementation":"fake"}},
                          "hook":{name:{"entry":str(root/settled.name)} for name in original}}}
    profile=root/"profile.json"
    profile.write_bytes(canon(cfg))

    def suffix(s):
        return "?"+urllib.parse.urlencode({"session_dir":s})

    def send(ask,session,label):
        ans=ask("POST","/request"+suffix(session),{"id":label,"type":"send","text":"fixture "+label})
        assert ans["ok"] and ans["output"]["text"]=="synthetic accepted answer",ans
        return ans["output"]["text"]

    def analyze(ask,session,expected,label):
        view=ask("GET","/analysis"+suffix(session))
        selected=view["selected"]
        assert selected["task"]["text"]=="fixture "+label and selected["error"] is None,selected
        assert selected["output"]["text"]=="synthetic accepted answer",selected
        all_hooks=[step["data"]["trace"] for step in selected["steps"] if step["data"]["kind"]=="hook"]
        if expected:
            trace,=all_hooks
            assert trace["input"]["event"]["event"]=="turn_settled",trace
            assert [row["module_id"] for row in trace["steps"]]==expected,trace
            assert all(row["outcome"]["status"]=="accepted" for row in trace["steps"]),trace
        else:
            assert all_hooks==[], all_hooks
        return selected["module_epoch"],selected["turn_id"]

    epochs=[]
    turns=[]
    with instance(root,bins["cli"],"live",profile) as (ask,subscribe,proc):
        session=ask("POST","/new-session",{"id":"fixture"})["output"]["session_dir"]
        with ThreadPoolExecutor(max_workers=1) as pool:
            old=pool.submit(send,ask,session,"old")
            try:
                until=time.monotonic()+7
                while not (root/"entered").exists():
                    assert time.monotonic()<until and not old.done(), old.result() if old.done() else "no old turn barrier"
                    time.sleep(.02)
                updated=ask("POST","/config/builder"+suffix(session),{"hooks":inverted})
                assert updated["hooks"]==inverted and not old.done()
                persisted=json.loads(profile.read_bytes())
                assert persisted["modules"]["hooks"]==inverted
                assert (root/"release").exists() is False
            finally:
                (root/"release").touch()
            old_answer=old.result(timeout=10)
        e,t=analyze(ask,session,[z,a],"old")
        epochs.append(e); turns.append(t)
        assert send(ask,session,"new")==old_answer
        e,t=analyze(ask,session,[a,z],"new")
        epochs.append(e); turns.append(t)

        with subscribe("/events"+suffix(session)) as next_reload:
            persisted["modules"]["hook_events"]={name:[] for name in original}
            pending=root/"pending.json"
            pending.write_bytes(canon(persisted))
            pending.replace(profile)
            reload_pair=next_reload()
            assert reload_pair[0]==epochs[-1],reload_pair
        assert send(ask,session,"muted")==old_answer
        e,t=analyze(ask,session,[],"muted")
        epochs.append(e); turns.append(t)
        assert len(set(turns))==3 and epochs==sorted(set(epochs)) and e==reload_pair[1]
        assert proc.poll() is None

    report={"core_candidate_tree":TREE,"core_upstream_base_commit":UPSTREAM_BASE,
            "sha256":PINS|{"runtime":HELPER_PIN,"witness":sha_file(witness),"settled":sha_file(settled),
                              **{name:sha(body) for name,body in hook_source.items()}},
            "published_reverse_order_while_old_turn_held":True,
            "trace_order":[[z,a],[a,z],[]],"admission_epochs":epochs,
            "muted_selected_export_in_trace":False,"same_accepted_answer":True,
            "same_core_and_session":True,"exit_code":0,"minimum_sampled_free_bytes":MIN_FREE}
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    run()
