"""Compare legacy and compact before-context frames on exact native Core."""
import argparse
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
CORE_BASE = "b657bfd7cbf9f11ad3853893392ffa1afe95f492"
MODULES = "ecb475ea49769dac060123b209f2fa4f4916dc21"
COMPONENT_SHA = "2dfd4c97f08f60b48ef9a3acf28f17924da29634"
HELPER_SHA = "ffdc316dc5b7c062479d876fd44f4116ab975a37"
PYTHON_SDK_SHA = "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
PINS = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "node": "acbe4b8d9153b841ed0697cbfc4f93e767386620edb745ab9358306c0a6f31aa",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
}

def disk_floor(path):
    for volume in (path, "/tmp"):
        assert shutil.disk_usage(volume).free >= 2**31, ("2 GiB disk floor", str(volume))

def registered(repo, object_name):
    return subprocess.check_output(["git", "-C", str(repo), "show", object_name])

def blob_sha(content):
    return hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()

@contextmanager
def instance(root, cli):
    disk_floor(root)
    token = secrets.token_hex(24)
    env = {k: str(root) for k in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
                                 "XDG_STATE_HOME", "TMPDIR", "PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin", LANG="C", TZ="UTC")
    args = [str(cli), "--config", str(root/"profile.json"), "--cwd", str(root), "--new-session",
            "server", "http", "--host", "127.0.0.1", "--port", "0", "--token", token, "--ready-stdout"]
    with (root/"stderr.log").open("wb") as stderr, subprocess.Popen(
            args, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=stderr,
    ) as proc:
        try:
            assert select.select([proc.stdout], [], [], 12)[0], "no HTTP readiness"
            ready = json.loads(proc.stdout.readline())
            address = urllib.parse.urlsplit(ready["origin"])
            assert ready["type"] == "http_ready" and address.hostname == "127.0.0.1"
            def ask(method, path, body=None):
                disk_floor(root)
                con = http.client.HTTPConnection(address.hostname, address.port, timeout=20)
                try:
                    con.request(method, path, body=None if body is None else json.dumps(body),
                                headers={"Content-Type":"application/json", "Authorization":f"Bearer {token}"})
                    result = con.getresponse()
                    data = result.read(1 << 21)
                    assert result.status == 200, (method, path, result.status, data)
                    return json.loads(data)
                finally:
                    con.close()
            yield ask
            assert ask("POST", "/request", {"type":"shutdown", "id":"stop"})["ok"]
            assert proc.wait(timeout=8) == 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

def arm(root, bins, files, shared):
    root.mkdir(mode=0o700)
    for name, content in files.items():
        (root/name).write_bytes(content)
    for name in ("hook.mjs", "workflow.py"):
        (root/name).write_bytes((HERE/name).read_bytes())
    def component(name, exports):
        return {"command":str(bins[name]),"exports":{slot:{mid:{}} for slot,mid in exports}}
    hooks=["change_ctx","observe_ctx"]
    cfg={
        "active_provider":"fake", "providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
        "tools":{"enabled":[]}, "modules":{"workflow":"context_probe","policy":"ask_write","session_storage":"jsonl",
            "hooks":hooks,"hook_events":{name:["before_context"] for name in hooks}},
        "components":{
            "driver":{"command":"/usr/bin/python3","args":["-B",str(root/"workflow.py")],
                "exports":{"workflow":{"context_probe":{}}}},
            "reference":component("reference",[("policy","ask_write"),("model","fake")]),
            "storage":component("storage",[("session_storage","jsonl")]),
            "observing-node":{"command":str(bins["node"]),"args":[str(root/"hook.mjs")],
                "exports":{"hook":{name:{} for name in hooks}}},
        },
        "module_config":{"model":{"fake":{"implementation":"fake"}},
            "hook":{"observe_ctx":{"shared":shared,"receipt":str(root/"wire.jsonl")}}},
    }
    (root/"profile.json").write_text(json.dumps(cfg))
    with instance(root,bins["cli"]) as ask:
        session=ask("POST","/new-session",{"id":"fixture"})["output"]["session_dir"]
        suffix="?"+urllib.parse.urlencode({"session_dir":session})
        ans=ask("POST","/request"+suffix,{"id":"probe","type":"send","text":"fixture context test"})
        assert ans["ok"] and ans["output"]["text"]=="same prepared context semantics", ans
    wires=[json.loads(line) for line in (root/"wire.jsonl").read_text().splitlines()]
    outcomes=json.loads((root/"workflow-receipt.json").read_text())
    assert [(r["reason"],r["source_rows"],r["candidate_rows"]) for r in wires]==[
        ("equal",5000,5000),("changed",5000,4999),("empty",0,0)]
    assert [r["marker"] for r in wires]==[shared,False,False]
    return wires,outcomes

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in (*PINS,"build-receipt","core-source","modules-source","patched-helper","scratch"):
        parser.add_argument("--"+name,required=True,type=Path)
    a=parser.parse_args()
    bins={key:getattr(a,key).resolve(strict=True) for key in PINS}
    for key,path in bins.items():
        with path.open("rb") as handle:
            assert hashlib.file_digest(handle,"sha256").hexdigest()==PINS[key], key
    build=json.loads(a.build_receipt.read_text())
    assert (build["tree"],build["core_commit"],build["elf_sha256"])==(TREE,CORE_BASE,PINS["cli"]), build
    component=registered(a.modules_source,MODULES+":components/module-runtime-js/component.mjs")
    helper=a.patched_helper.read_bytes()
    sdk=registered(a.core_source,TREE+":examples/modules/component_runtime.py")
    assert (blob_sha(component),blob_sha(helper),hashlib.sha256(sdk).hexdigest())==(
        COMPONENT_SHA,HELPER_SHA,PYTHON_SDK_SHA)
    root=a.scratch.absolute()
    disk_floor(root.parent)
    assert not root.exists() and not root.is_symlink()
    root.mkdir(mode=0o700)
    files={"component.mjs":component,"shared-context.mjs":helper,"component_runtime.py":sdk}
    arms={name:arm(root/name,bins,files,name=="shared") for name in ("legacy","shared")}
    lhs,lo=arms["legacy"]
    rhs,ro=arms["shared"]
    assert lo==ro, (lo,ro)
    for l,r in zip(lhs,rhs):
        stable=lambda obj:{k:v for k,v in obj.items() if k not in ("wire_frame_bytes","marker","raw_output_rows")}
        assert stable(l)==stable(r), (l,r)
    deltas=[l["wire_frame_bytes"]-r["wire_frame_bytes"] for l,r in zip(lhs,rhs)]
    assert deltas[0]>1_000_000 and deltas[1:]==[0,0], deltas
    print(json.dumps({"core_exact_tree":TREE,"core_base":CORE_BASE,"modules_source_commit":MODULES,
        "binary_sha256":PINS,"module_js_broker_git_blob":COMPONENT_SHA,"patched_helper_git_blob":HELPER_SHA,
        "core_python_sdk_sha256":PYTHON_SDK_SHA,"legacy":lhs,"shared":rhs,"wire_bytes_saved":deltas,
        "identical_callback_outputs":lo,"accepted_http_turns":2,"clean_core_exits":2,
        "scope":"real Core and Modules Node component broker; synthetic workflow and synthetic observing hooks only"},
        ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
