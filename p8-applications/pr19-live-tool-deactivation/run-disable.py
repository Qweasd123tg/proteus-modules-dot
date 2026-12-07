"""Existing exact headless HTTP Core. Disable only one fixed read-only tool."""
from pathlib import Path
import argparse
import concurrent.futures as cf
import hashlib
import http.client
import json
import os
import secrets
import select
import subprocess
import time
import urllib.parse

home = Path(__file__).resolve().parent
tree = "a08def9163b5e82efbce95de0da8e745deb2f4c9"
parser = argparse.ArgumentParser(description=__doc__)
for role in ("cli", "build-receipt", "reference", "storage", "core-source"):
    parser.add_argument("--"+role, required=True, type=Path)
parser.add_argument("--run", required=True,
                    help="new test-only subfolder next to this driver")
opts = parser.parse_args()
run = opts.run
assert run not in ("", ".", "..") and Path(run).name == run
cli, reference, storage = (p.resolve(strict=True) for p in
                           (opts.cli, opts.reference, opts.storage))
source = opts.core_source.resolve(strict=True)
build = json.loads(opts.build_receipt.read_text())
def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
cli_pin = "3797593002b2919769045373ad1ad0c82f2cafab536f65fbfaaea9a7ac888358"
reference_pin = "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c"
storage_pin = "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06"
assert build["tree"] == tree and build["elf_sha256"] == cli_pin
assert sha(cli) == cli_pin and sha(reference) == reference_pin and sha(storage) == storage_pin
root = home/run
root.mkdir(mode=0o700)
helper = subprocess.check_output(["git","-C",str(source),"show",f"{tree}:examples/modules/component_runtime.py"])
assert hashlib.sha256(helper).hexdigest() == "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"
(root/"component_runtime.py").write_bytes(helper)
peer = (home/"fixed-peer.py").read_text()
def install(label):
    out = root/label/"bin"/"p19-probe"
    out.parent.mkdir(parents=True)
    out.write_text("#!/usr/bin/python3 -B\n" + peer.replace('"__ROLE__"',repr(label)).replace('"__FIXTURE_ROOT__"',repr(str(root))))
    out.chmod(0o500)
    return out
a,workflow,policy = [install(name) for name in ("A","workflow","policy")]
pins = {str(p.relative_to(root)):sha(p) for p in (a,workflow,policy)}

def desc(p,slot,mid):
    return {"command":str(p),"exports":{slot:{mid:{}}}}
profile = root/"profile.json"
cfg = {"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
       "tools":{"enabled":["p19_live_probe"]},
       "modules":{"workflow":"live_fixture","policy":"live_read_only","session_storage":"jsonl"},
       "components":{"workflow":desc(workflow,"workflow","live_fixture"),
                     "policy":desc(policy,"policy","live_read_only"),
                     "probe-alias":desc(a,"tool","example.live_probe"),
                     "test-model":desc(reference,"model","fake"),
                     "test-store":desc(storage,"session_storage","jsonl")},
       "module_config":{"model":{"fake":{"implementation":"fake"}}}}
profile.write_text(json.dumps(cfg))
token = secrets.token_hex(24)
env = {k:str(root) for k in ("HOME","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","XDG_STATE_HOME","TMPDIR","PROTEUS_HOME")}
env.update(PATH="/usr/bin:/bin",LANG="C",TZ="UTC")
args = [str(cli),"--config",str(profile),"--cwd",str(root),"--new-session","server","http",
        "--host","127.0.0.1","--port","0","--token",token,"--ready-stdout"]
with (root/"stderr.log").open("wb") as stderr, subprocess.Popen(
    args,cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=stderr
) as proc:
    try:
        assert select.select([proc.stdout],[],[],8)[0], "no HTTP readiness"
        ready=json.loads(proc.stdout.readline())
        address=urllib.parse.urlsplit(ready["origin"])
        assert ready["type"]=="http_ready" and address.hostname=="127.0.0.1"
        def ask(method,path,body=None):
            con=http.client.HTTPConnection(address.hostname,address.port,timeout=20)
            try:
                con.request(method,path,body=None if body is None else json.dumps(body),
                    headers={"Content-Type":"application/json","Authorization":f"Bearer {token}"})
                resp=con.getresponse()
                data=resp.read(2<<20)
                assert resp.status==200,(method,path,resp.status,data)
                return json.loads(data)
            finally: con.close()
        def suffix(session): return "?"+urllib.parse.urlencode({"session_dir":session})
        def fresh(label):
            ans=ask("POST","/new-session",{"id":label})
            assert ans["ok"],ans
            return ans["output"]["session_dir"]
        def send(session,label):
            ans=ask("POST","/request"+suffix(session),{"type":"send","id":label,"text":"fixed P19 probe"})
            assert ans["ok"],ans
            assert ans["output"]["text"].startswith("P19 "),ans
            return json.loads(ans["output"]["text"][4:])
        old_session=ask("GET","/bootstrap").get("session_dir") or fresh("a-start")
        with cf.ThreadPoolExecutor(max_workers=1) as pool:
            prior=pool.submit(send,old_session,"probe-a")
            try:
                deadline=time.monotonic()+8
                while not (root/"A-entered").exists():
                    assert time.monotonic()<deadline and not prior.done(), prior.result() if prior.done() else "A did not start"
                    time.sleep(.01)
                apid=int((root/"A-entered").read_text())
                assert (root/"invocations").read_text().splitlines()==[str(apid)]
                reply=ask("POST","/config/builder"+suffix(old_session),{"tools_enabled":[]})
                persisted=json.loads(profile.read_bytes())
                assert persisted["tools"]["enabled"]==[],reply
                assert persisted["components"]["probe-alias"]["command"]==str(a),reply
                assert not prior.done(),"A finished before deactivation was observed"
                new_session=fresh("new-after-disable")
                assert old_session != new_session
                denied=send(new_session,"probe-new-denied")
                assert denied=={"denied":"unknown tool: p19_live_probe"},denied
                assert not prior.done() and Path(f"/proc/{apid}").is_dir()
                assert (root/"invocations").read_text().splitlines()==[str(apid)]
            finally:
                (root/"A-release").touch()
            old=prior.result(timeout=8)
        assert old=={"version":"A","pid":apid},old
        same_session=send(old_session,"probe-a-after-finish")
        assert same_session=={"denied":"unknown tool: p19_live_probe"},same_session
        invocations = (root/"invocations").read_text().splitlines()
        discoveries = (root/"discoveries").read_text().splitlines()
        assert invocations==[str(apid)],invocations
        assert all(sha(root/path)==pin for path,pin in pins.items())
        stop=ask("POST","/request",{"type":"shutdown","id":"stop"})
        assert stop["ok"] and proc.wait(timeout=10)==0,stop
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
report={"tree":tree,"pins":{"cli":cli_pin,"reference":reference_pin,"storage":storage_pin},
        "active_old_call_result":old,"new_session_attempt":denied,
        "original_session_next_turn":same_session,
        "distinct_sessions":True,"a_observed_alive_during_new_denial":True,
        "new_session_invocation_denied":True,"original_session_next_invocation_denied":True,
        "a_reply_matches_pre_reload_worker":True,"saved_tools_enabled_empty":True,
        "package_path_and_bytes_unchanged":True,
        "actual_probe_invocation_pids":[int(pid) for pid in invocations],
        "discovery_process_pids":[int(pid) for pid in discoveries],
        "discovery_listed_noninvocation_process":any(pid != str(apid) for pid in discoveries),
        "unchanged_fixture_sha256":pins}
(root/"receipt.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
