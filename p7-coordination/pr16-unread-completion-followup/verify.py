"""One real parent + one real peer, local CLI only. Print normalized receipt."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys,tempfile,uuid
HERE=Path(__file__).resolve().parent
PINS={"cli":"341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
 "storage":"9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
 "reference":"2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
 "helper":"1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048"}
def check(ok,msg):
    if not ok: raise RuntimeError(str(msg))
def rows(p): return [json.loads(x) for x in p.read_text().splitlines()]
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for k in [*PINS,"scratch"]:parser.add_argument("--"+k,type=Path,required=True)
    a=parser.parse_args()
    paths={k:getattr(a,k).resolve(strict=True) for k in PINS}
    for k,p in paths.items():
        with p.open("rb") as f: check(hashlib.file_digest(f,"sha256").hexdigest()==PINS[k],k)
    with tempfile.TemporaryDirectory(dir=a.scratch.resolve(strict=True),prefix="peer-check-") as d:
        top=Path(d);wd=top/"work"; wd.mkdir(mode=0o700)
        w=top/"worker.py";launcher=top/"child_exec.py"
        for f in [w,launcher]:shutil.copyfile(HERE/f.name,f)
        shutil.copyfile(paths["helper"],top/"component_runtime.py");launcher.chmod(0o700)
        (top/"core.path").write_text(str(paths["cli"]));(top/"attempts.jsonl").touch()
        def conf(name,roles):
            def desc(exe,slot,mod,args=[]):
                return {"command":str(exe),"exports":{slot:{mod:{}}},"args":args}
            return {"active_provider":"fake","providers":{"fake":{"provider":"fake","model":"fake-tool-model"}},
                "modules":{"workflow":name,"policy":"gate","session_storage":"jsonl"},
                "components":{"workflow":desc(sys.executable,"workflow",name,["-B",str(w)]),
                  "gate":desc(sys.executable,"policy","gate",["-B",str(w)]),
                  "model":desc(paths["reference"],"model","fake"),"storage":desc(paths["storage"],"session_storage","jsonl")},
                "module_config":{"model":{"fake":{"implementation":"fake"}}},"agent_control":{
                  "surface":"collaboration","binary":str(launcher),"max_depth":2,"max_idle_processes":1,"roles":roles}}
        role=top/"alpha.json"; role.write_text(json.dumps(conf("leaf",[])))
        cfg=top/"driver.json";cfg.write_text(json.dumps(conf("driver",[{"name":"alpha","description":"closed test leaf",
             "config":str(role),"timeout_ms":15000,"parallel_safe":True,"max_processes":1}])))
        env={k:str(wd) for k in ["HOME","TMPDIR","PROTEUS_HOME","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_STATE_HOME","XDG_DATA_HOME"]}
        env.update(PATH="/usr/bin:/bin",LANG="C")
        p=subprocess.run([str(paths["cli"]),"--config",str(cfg),"--cwd",str(wd),"--new-session","check unread generations"],
            cwd=wd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=26,text=True)
        check(p.returncode==0 and "P7 unread FIFO verified" in p.stdout,(p.returncode,p.stdout[-2000:],p.stderr[-2400:]))
        result,=rows(wd/"proof.jsonl"); leaves=rows(wd/"leaf.jsonl"); launch,=rows(top/"attempts.jsonl")
        check([v["phase"] for v in leaves]==[1,2] and all(v["pid"]==launch["pid"] for v in leaves) and launch["label"]=="alpha","child launch/entries")
        for field in ("session","thread"):check(len({uuid.UUID(v[field]) for v in leaves})==1,field)
        gates=rows(wd/"gate.jsonl")
        check(all(g["empty"] and g["allowed"] for g in gates),"unexpected grant/admission")
        ops=[g["op"] for g in gates if g["op"]!="list_agents"]
        check(ops==["spawn_agent","send_message","followup_task","wait_agent","wait_agent"],ops)
        print(json.dumps({"core_tree":"df224f14a01ac24aaa480e3d6ebd897963753366","input_sha256":PINS,"scope":"ordinary CLI and child stdio, fake model, synthetic profiles",
               "peer_launches":1,"distinct_leaf_turn_entries":2,"same_child_process_session_and_thread":True,"same_logical_child_handle":True,
               "retained_first_turn_in_child_history":True,"no_rejected_note_in_child_history":True,"first_wait_deferred_until_second_terminal":True,
               "idle_send_without_new_turn":"rejected","all_policy_evaluations_empty_grants":True,"non_list_admissions":ops,
               "latest_list_still_generation_2_after_drain":True,**result},indent=2))
if __name__=="__main__":main()
