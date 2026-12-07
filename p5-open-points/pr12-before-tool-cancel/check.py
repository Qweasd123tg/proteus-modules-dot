"""Exact native Core: cancel during the first ordered before_tool; verify the effect and cold journal."""
import argparse
import time
import uuid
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
TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
UPSTREAM_BASE = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
PINS = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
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


def wait_for(fn, what):
    until=time.monotonic()+8
    while time.monotonic()<until:
        v=fn()
        if v:return v
        time.sleep(.02)
    raise AssertionError(what)

def run():
    parent,bins,helper,sdk=paths()
    check_disk(parent.parent)
    parent.mkdir(mode=0o700)
    reports=[]
    for mode in ("control","cancel"):
        root=parent/mode
        root.mkdir(mode=0o700)
        (root/"component_runtime.py").write_bytes(helper)
        for name,body in sdk.items():(root/name).write_bytes(body)
        for name in ["fixture.py","entry.mjs"]:shutil.copyfile(HERE/name,root/name)
        if mode=="cancel":(root/"hold").touch()
        def fixture(slot,name):return {"command":"/usr/bin/python3","args":["-B",str(root/"fixture.py")],"exports":{slot:{name:{}}}}
        order=["first","second"]
        cfg={"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
             "tools":{"enabled":["marker"]},"modules":{"workflow":"witness","policy":"gate","session_storage":"jsonl",
               "hooks":order,"hook_events":{n:["before_tool"] for n in order}},
             "components":{"workflow-fixture":fixture("workflow","witness"),"tool-fixture":fixture("tool","marker"),
               "fixture-policy":fixture("policy","gate"),"ref":{"command":str(bins["reference"]),"exports":{"model":{"fake":{}}}},
               "storage":{"command":str(bins["storage"]),"exports":{"session_storage":{"jsonl":{}}}},
               "hook-sdk":{"command":str(bins["node"]),"args":[str(root/"worker.mjs")],"exports":{"hook":{n:{} for n in order}}}},
             "module_config":{"model":{"fake":{"implementation":"fake"}},
               "hook":{n:{"entry":str(root/"entry.mjs"),"settings":{"tag":n}} for n in order}}}
        profile=root/"profile.json"
        profile.write_bytes(canon(cfg))
        marker=root/"markers"
        effect=root/"effect"
        markers=lambda:marker.read_text().splitlines() if marker.exists() else []
        with instance(root,bins["cli"],mode,profile) as ask:
            new=ask("POST","/new-session",{"id":"new"})
            assert new["ok"],new
            session=Path(new["output"]["session_dir"])
            assert session.is_relative_to(root)
            journal=session/"journal.jsonl"
            s="?"+urllib.parse.urlencode({"session_dir":str(session)})
            rid=str(uuid.uuid4())
            ack=ask("POST","/send-async",{"id":rid,"session_dir":str(session),"text":"before tool probe"})
            assert ack["ok"] and ack["output"]["run_id"]==rid and ack["output"]["accepted"],ack
            if mode=="cancel":
                wait_for(lambda:markers()==["first"], "no first hook barrier")
                assert not effect.exists()
                cancel=ask("POST","/cancel"+s,{"id":"cancel","target_id":rid})
                assert cancel["ok"],cancel
            def settled():
                if not journal.exists():return None
                try: rows=[json.loads(l) for l in journal.read_text().splitlines()]
                except json.JSONDecodeError:return None
                return [r for r in rows if r["kind"]=="turn_settled"]
            records=wait_for(settled,"no persisted settlement")
            assert len(records)==1
            raw=records[0]["payload"]["value"]
            status=raw["status"]
            assert status==("canceled" if mode=="cancel" else "success"),(mode,raw)
            expected=["first"] if mode=="cancel" else ["first","second","effect"]
            assert markers()==expected and effect.exists()==(mode=="control")
            if effect.exists():assert effect.read_text()=="exactly once\n"
        # First Core and its children have terminated. Read the genuine journal independently.
        digest=sha_file(journal)
        with instance(root,bins["cli"],"fresh",profile) as fresh:
            view=fresh("GET","/analysis"+s)["selected"]
            assert view["task"]["text"]=="before tool probe" and view["turn_id"]==records[0]["turn_id"],view
            if mode=="cancel":assert view["error"] and ("cancel" in str(view["error"]).lower()),view
            else:assert view["output"]["text"]=="written" and view["error"] is None,view
        assert digest==sha_file(journal) and markers()==expected
        cold=[json.loads(l) for l in journal.read_text().splitlines()]
        assert [r for r in cold if r["kind"]=="turn_settled"]==records
        results=[r["payload"]["value"]["result"] for r in cold if r["kind"]=="tool_result_recorded"]
        calls=[r["payload"]["value"] for r in cold if r["kind"]=="tool_call_recorded"]
        assert calls and all(c["call"]["name"]=="marker" for c in calls)
        assert len({c["call"]["id"] for c in calls})==1
        if mode=="control":
            result,=results
            assert result["ok"] and result["call_id"]==calls[0]["call"]["id"]
            assert not raw["error"] and raw["output"]["text"]=="written"
        else:
            assert not results and raw["output"] is None and "cancel" in raw["error"].lower()
        reports.append({"case":mode,"markers":markers(),"tool_result_records":len(results),"effect":effect.exists(),"durable_status":status,
                        "durable_settled_records":len(records),"fresh_core_loaded_same_turn":True,"journal_unchanged_after_cold_read":True})
    print(json.dumps({"tree":TREE,"pins":PINS,"cases":reports,"minimum_free_bytes":MIN_FREE},indent=2))

if __name__=="__main__":run()
