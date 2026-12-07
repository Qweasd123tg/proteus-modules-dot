"""Combined-gate repeat of stable loopback fixture, only on independently pinned native Core."""
from pathlib import Path
import argparse, hashlib, http.client, json, os, secrets, select, shutil, signal, subprocess, sys, tempfile, time, urllib.parse, uuid

here=Path(__file__).resolve().parent
pins={
 "cli":None,
 "storage":"9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
 "reference":"2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
 "helper":"1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
}
parser=argparse.ArgumentParser(description=__doc__)
for name in pins: parser.add_argument("--"+name,type=Path,required=True)
parser.add_argument("--build-receipt",type=Path,required=True)
parser.add_argument("--expected-elf-sha256",required=True)
opts=parser.parse_args()
tree="bbe3fdffb3774256279821c3fd07d6fe783ceb9d"
receipt=json.loads(opts.build_receipt.read_text())
assert receipt["tree"]==tree and receipt["core_commit"]=="b657bfd7cbf9f11ad3853893392ffa1afe95f492"
assert receipt["base_tree"]=="b657aa95ab8ef9e92f8a7f65aa19925a17960733"
assert receipt["source_blobs_verified_before_after"]>100
assert receipt["lib"]["returncode"]==receipt["cli"]["returncode"]==0
assert receipt["patches"][-1]["result_tree"]==tree
assert {p["sha256"] for p in receipt["patches"]}=={
 "efd3b82eae6c37f7cfafa391ecc0150cf2084ebe30d785e8f52c846631522825",
 "82e694ec7c1895e1753e92ecc4359eb059481f92552fe9597b1acb5ff7ba0a19",
 "461a4191f54d5836af4662c47e7f45137969c948cb8cda0ed8aeb33e79c21dd6"}
assert receipt["elf_sha256"]==opts.expected_elf_sha256 and len(opts.expected_elf_sha256)==64
pins["cli"]=opts.expected_elf_sha256
assert opts.cli.stat().st_size==receipt["bytes"]
suffix="-bbe3fdff"
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
paths={name:getattr(opts,name).resolve(strict=True) for name in pins}
for name,p in paths.items(): assert sha(p)==pins[name], name
def read_rows(p): return [json.loads(line) for line in p.read_text().splitlines()]

def experiment(mode, root, err):
    cli, storage, ref, helper = (paths[name] for name in pins)
    fixtures=root/"crates/proteus-core/tests/fixtures"; fixtures.mkdir(parents=True)
    helper_dest=root/"examples/modules"; helper_dest.mkdir(parents=True)
    shutil.copyfile(helper,helper_dest/helper.name)
    workflow,policy=(Path(shutil.copyfile(here/name,fixtures/name)) for name in ("workflow.py","policy.py"))
    package=(here/"package-fixture.py").read_text()
    def install(label):
        out=root/label/"bin"/"p19-probe"
        out.parent.mkdir(parents=True)
        out.write_text("#!/usr/bin/python3 -B\n"+package.replace('"__ROLE__"',repr(label)).replace('"__FIXTURE_ROOT__"',repr(str(helper_dest))))
        out.chmod(0o500)
        return out
    a,b=(install(label) for label in ("A","B"))
    (helper_dest/"A-release").touch()
    leaf,driver=root/"leaf.json",root/"driver.json"
    def desc(command,slot,id,args=None):
        return {"command":str(command),"exports":{slot:{id:{}}},"args":args or []}
    def config(selected):
        return {
            "active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
            "modules":{"workflow":selected,"policy":"fixture_allow_all","session_storage":"jsonl"},
            "components":{
                "workflow":desc(sys.executable,"workflow",selected,["-B",str(workflow)]),
                "policy":desc(sys.executable,"policy","fixture_allow_all",["-B",str(policy)]),
                "reference":desc(ref,"model","fake"), "storage":desc(storage,"session_storage","jsonl"),
            },
            "module_config":{"model":{"fake":{"implementation":"fake"}}},"agent_control":{
                "binary":str(cli),"surface":"collaboration","max_depth":2,"max_idle_processes":1,
            },
        }
    leaf.write_text(json.dumps(config("leaf")))
    cfg=config("driver")
    cfg["tools"]={"enabled":["p19_live_probe"]}
    cfg["components"]["probe-alias"]=desc(a,"tool","example.live_probe")
    cfg["agent_control"]["roles"]=[{"name":"leaf","description":"Closed local role",
      "config":str(leaf),"timeout_ms":15000,"parallel_safe":True,"max_processes":1}]
    driver.write_text(json.dumps(cfg))
    stable={p:sha(p) for p in (leaf,workflow,policy,helper_dest/helper.name,a,b)}
    env={k:str(root) for k in ("HOME","TMPDIR","XDG_CONFIG_HOME","XDG_CACHE_HOME",
                                 "XDG_STATE_HOME","XDG_DATA_HOME","PROTEUS_HOME")}
    env.update(PATH="/usr/bin:/bin",LANG="C")
    headers={"Authorization":"Bearer "+secrets.token_hex(24),"Content-Type":"application/json"}
    token=headers["Authorization"].split()[1]
    cmd=[str(cli),"--config",str(driver),"--cwd",str(root),"--new-session","server","http",
        "--host","127.0.0.1","--port","0","--token",token,"--ready-stdout"]
    with subprocess.Popen(cmd,env=env,cwd=root,start_new_session=True,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=err,text=True) as proc:
        try:
            assert select.select([proc.stdout],[],[],10)[0],"no HTTP ready"
            ready=json.loads(proc.stdout.readline())
            addr=urllib.parse.urlsplit(ready["origin"])
            assert ready["type"]=="http_ready" and addr.hostname=="127.0.0.1"
            def req(method,path,body=None):
                con=http.client.HTTPConnection(addr.hostname,addr.port,timeout=12)
                try:
                    con.request(method,path,None if body is None else json.dumps(body),headers)
                    reply=con.getresponse()
                    data=json.loads(reply.read(2<<20))
                    assert reply.status==200 and data.get("ok",True),(path,reply.status,data)
                    return data
                finally: con.close()
            path=req("POST","/new-session",{"id":"test"})["output"]["session_dir"]
            suffix="?"+urllib.parse.urlencode({"session_dir":path})
            def send(what):
                info=req("POST","/send",{"session_dir":path,"id":str(uuid.uuid4()),"text":"fixture "+what})
                return json.loads(info["output"]["text"])
            def result(what):
                reply=send(what)
                assert reply["ok"], (what,reply)
                return json.loads(reply["output"])
            def completion():
                end=time.monotonic()+8
                while time.monotonic()<end:
                    data=result("wait")
                    if data["agents"]:
                        one,=data["agents"]
                        assert one["status"]=="completed",one
                        return one
                    time.sleep(.05)
                raise RuntimeError("no completion")
            assert result("package")["version"]=="A"
            initial=result("spawn")
            first=completion()
            assert first["path"]==initial["path"]=="/root/probe" and first["generation"]==initial["generation"]==1
            assert first["summary"]=="closed peer result 4713 initial"
            thread=first["child_thread_id"]; uuid.UUID(thread)
            before_pid,=read_rows(root/"child.jsonl")
            assert before_pid["turn"]=="initial" and Path("/proc",str(before_pid["core_pid"])).exists()
            if mode=="removed":
                updated=json.loads(driver.read_text())
                updated["agent_control"]["roles"][0]["name"]="replacement"
                tmp=driver.with_suffix(".tmp"); tmp.write_text(json.dumps(updated)); tmp.replace(driver)
            if mode!="same":
                req("POST","/config/builder"+suffix,{"component_packages":[{
                    "id":"probe-package","command":[str(b)],"exports":{"tool":["example.live_probe"]},
                    "replace":[{"id":"probe-alias","command":str(a),"expected_executable":str(a)}],
                }]})
                saved=json.loads(driver.read_text())
                assert saved["components"]["probe-alias"]["command"]==str(b)
                if mode=="update":
                    assert saved["agent_control"]==cfg["agent_control"]
                else:
                    assert saved["agent_control"]["roles"][0]["name"]=="replacement"
                assert result("package")["version"]=="B"
            if mode=="removed":
                stale=send("stale role")
                assert not stale["ok"] and "/agent_type" in stale["error"] and "replacement" in stale["error"],stale
            listed,=result("list")["agents"]
            assert listed["path"]==initial["path"] and listed["generation"]==1
            reply=send("followup")
            if mode=="same":
                assert reply["ok"],reply
                receipt=json.loads(reply["output"])
                assert receipt["delivery"]=="resumed" and receipt["generation"]==2,receipt
                next_result=completion()
                assert next_result["generation"]==2 and next_result["summary"]=="closed peer result 4713 continued"
                assert next_result["child_thread_id"]==thread
                original,next_pid=read_rows(root/"child.jsonl")
                assert original["core_pid"]==next_pid["core_pid"] and next_pid["turn"]=="continued"
            else:
                assert not reply["ok"], reply
                assert reply["error"]=="collaboration agent '/root/probe' has no resumable task id: the original helper runtime was closed",reply
                assert not listed.get("child_thread_id"),listed
                assert read_rows(root/"child.jsonl")==[before_pid]
                assert result("wait")["agents"]==[]
                end,=result("list")["agents"]
                assert end["generation"]==1 and end["status"]=="completed",end
            assert all(sha(p)==h for p,h in stable.items())
            req("POST","/shutdown",{})
            assert proc.wait(timeout=8)==0
            return {"package": "A (unchanged)" if mode=="same" else "verified B in same session",
                    "baseline_retained_task_id":bool(thread),"listed_resumable_after":bool(listed.get("child_thread_id")),
                    "same_role":mode!="removed","followup_ok":reply["ok"],
                    "error":reply.get("error"),"verified_child_turns":2 if mode=="same" else 1,
                    "old_role_admission_rejected":mode=="removed"}
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try: proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL); proc.wait()

out={}
for mode in ("same","update","removed"):
    with tempfile.TemporaryDirectory(dir=here,prefix=mode+".") as path,(here/(mode+suffix+".log")).open("w") as err:
        out[mode]=experiment(mode,Path(path),err)
        print(json.dumps({mode:out[mode]}),flush=True)
with (here/("verification"+suffix+".json")).open("w") as result:
    json.dump({"core_tree":tree,"build_receipt_sha256":sha(opts.build_receipt),"pins":pins,"cases":out},result,indent=2)
    result.write("\n")
