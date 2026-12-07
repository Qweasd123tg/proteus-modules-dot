"""Native headless quota witness, Python 3.11+, Linux. No shell, network, hardware or production data."""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE=Path(__file__).resolve().parent
TREE="df224f14a01ac24aaa480e3d6ebd897963753366"
PINS={"cli":"341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "reference":"2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage":"9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "helper":"1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"}
CAP="too many concurrent subagent children (max_parallel 1)"
def check(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def write(p,x):p.write_text(json.dumps(x),encoding="utf8")
def rows(p):
    if not p.exists():return []
    # Last append may still be in flight. Parse only newline-terminated records.
    chunks=p.read_bytes().split(b"\n")
    return [json.loads(x) for x in chunks[:-1] if x]
def cfg(files,top,side,roles):
    def component(slot,mod):
        return {"command":sys.executable,"args":["-B",str(top/"worker.py")],"exports":{slot:{mod:{}}}}
    return {"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
        "modules":{"workflow":side,"policy":"closed","session_storage":"jsonl"},
        "components":{"w":component("workflow",side),"p":component("policy","closed"),
             "ref":{"command":str(files["reference"]),"exports":{"model":{"fake":{}}}},
             "storage":{"command":str(files["storage"]),"exports":{"session_storage":{"jsonl":{}}}}},
        "module_config":{"model":{"fake":{"implementation":"fake"}}},
        "event_log":{"path":str(top/(side+"-events.jsonl"))},
        "agent_control":{"binary":str(top/"child_exec.py"),"max_parallel":1,"max_depth":2,
                         "max_idle_processes":0,"surface":"task","roles":roles}}

def verify(args):
    files={k:getattr(args,k).resolve(strict=True) for k in ("cli","storage","reference")}
    files["helper"]=args.core_source.resolve(strict=True)/"examples/modules/component_runtime.py"
    check({k:sha(v) for k,v in files.items()}==PINS,"incorrect pinned inputs")
    with tempfile.TemporaryDirectory(dir=args.scratch.resolve(strict=True),prefix="closed-quota-") as tmp:
        top=Path(tmp); wd=top/"workspace";wd.mkdir(mode=0o700)
        for name in ("worker.py","child_exec.py"):shutil.copyfile(HERE/name,top/name)
        shutil.copyfile(files["helper"],top/"component_runtime.py")
        (top/"child_exec.py").chmod(0o700); (top/"core.path").write_text(str(files["cli"]))
        write(top/"alpha.json",cfg(files,top,"leaf",[]));write(top/"parent.json",cfg(files,top,"parent",
             [{"name":"alpha","description":"closed local quota fixture","config":str(top/"alpha.json"),
               "max_processes":2,"parallel_safe":True,"timeout_ms":19000}]))
        env={k:str(wd) for k in ("HOME","PROTEUS_HOME","TMPDIR","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_STATE_HOME","XDG_DATA_HOME")}
        env.update(PATH="/usr/bin:/bin",LANG="C")
        p=subprocess.Popen([str(files["cli"]),"--config",str(top/"parent.json"),"--cwd",str(wd),"--new-session","run quota witness"],
            env=env,cwd=wd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            deadline=time.monotonic()+12
            while time.monotonic()<deadline:
                log=rows(top/"parent-events.jsonl"); enter=rows(wd/"entered.jsonl"); started=rows(top/"attempts.jsonl")
                refused=[event["event"]["ToolFinished"]["result"] for event in log if "ToolFinished" in event["event"] and CAP in str(event["event"]["ToolFinished"]["result"].get("error"))]
                if len(refused)==1 and len(enter)==1 and len(started)==1:break
                if p.poll() is not None:break
                time.sleep(.01)
            check(len(refused)==len(enter)==len(started)==1,"no single refusal + held leaf before release: "+str((len(refused),enter,started,[list(r["event"]) for r in log][-18:])))
            prior,=refused; first,=enter; launch,=started
            check(launch=={"label":"alpha","pid":first["core_pid"]} and p.poll() is None,"not the one launched child")
            check(not (wd/"release").exists(),"unexpected early release")
            (wd/"release").touch()
            out,err=p.communicate(timeout=16)
            check(p.returncode==0 and "P6 slot witness passed" in out,f"native result {p.returncode}: {out[-500:]} {err[-500:]}")
            result,=rows(wd/"outcome.jsonl"); gates=rows(wd/"decisions.jsonl"); entries=rows(wd/"entered.jsonl"); launches=rows(top/"attempts.jsonl")
            check([e["label"] for e in entries]==[result["winner"],result["loser"]] and result["winner"]==first["label"],"retry changed prompt")
            check(launches==[{"label":"alpha","pid":r["core_pid"]} for r in entries] and len(launches)==2 and len({x["pid"] for x in launches})==2,"launch count")
            check(prior["call_id"]==result["refused_id"] and not prior["ok"],"uncorrelated refusal")
            check(len(gates)==3 and {g["id"] for g in gates}==set(result["initial_ids"]+[result["retry_id"]]) and len(set(result["initial_ids"]+[result["retry_id"]]))==3,"not exactly three unique policy admissions")
            check({g["id"]:g["label"] for g in gates} == dict(zip(result["initial_ids"]+ [result["retry_id"]], ["amber","blue",result["loser"]])), "admitted inputs differ from correlated results")
            return {"core_tree":TREE,"inputs_sha256":PINS,"max_parallel":1,"role_max_processes":2,"task_batch_width":2,
                "one_allowed_role_two_different_inputs":True,"known_simultaneous_child_limit_rejection_before_release":True,
                "child_process_launches_before_release":1,"correlated_call_results_in_request_order":True,
                "initial_success":1,"initial_refused":1,"refusal":prior["error"],"explicit_retry_same_loser_input_succeeded":True,
                "child_process_launches_total":2,"policy_evaluations":3,"parent_exit":0}
        finally:
            if p.poll() is None:
                (wd/"release").touch(exist_ok=True)
                try:p.communicate(timeout=4)
                except subprocess.TimeoutExpired:p.terminate();p.communicate(timeout=5)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("cli","storage","reference","core-source","scratch"):parser.add_argument("--"+key,required=True,type=Path)
    print(json.dumps(verify(parser.parse_args()),indent=2))
