"""One real parent and two separate peers. Prints one normalized pass receipt."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,signal,subprocess,sys,tempfile,uuid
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
                  "surface":"collaboration","binary":str(launcher),"max_depth":2,"max_idle_processes":2,"roles":roles}}
        role=top/"alpha.json"; role.write_text(json.dumps(conf("leaf",[])))
        cfg=top/"driver.json";cfg.write_text(json.dumps(conf("driver",[{"name":"alpha","description":"closed mailbox leaf",
             "config":str(role),"timeout_ms":15000,"parallel_safe":True,"max_processes":2}])))
        env={k:str(wd) for k in ["HOME","TMPDIR","PROTEUS_HOME","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_STATE_HOME","XDG_DATA_HOME"]}
        env.update(PATH="/usr/bin:/bin",LANG="C")
        cmd = [str(paths["cli"]), "--config", str(cfg), "--cwd", str(wd),
               "--new-session", "check running mailbox"]
        with subprocess.Popen(cmd, cwd=wd, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              start_new_session=True, text=True) as proc:
            try:
                out, err = proc.communicate(timeout=32)
            except subprocess.TimeoutExpired:
                # Only the test-owned process group created above.
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    out, err = proc.communicate(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    out, err = proc.communicate(timeout=3)
            check(proc.returncode==0 and "P7 active mailbox witnessed" in out,
                  (proc.returncode, out[-2500:], err[-3700:]))
        def read(name):
            return json.loads((wd / (name + ".json")).read_text())
        north=[read(k) for k in ("north-seed","north-1","north-2")]
        south=read("south-seed")
        check({p.name for p in wd.glob("*.json")}==
              {s+".json" for s in ("north-seed","north-1","north-2","south-seed","north-queue","south-queue","proof")},
              "unexpected workflow phase")
        for field in ("pid","session","thread"):
            check(len({n[field] for n in north})==1 and north[0][field]!=south[field],
                  "wrong physical identities: "+field)
        check(len({uuid.UUID(n["turn"]) for n in [*north,south]})==4, "expected 4 distinct turns")
        for n in [*north,south]:
            uuid.UUID(n["session"]); uuid.UUID(n["thread"])
        attempts=rows(top/"attempts.jsonl")
        check(len(attempts)==2 and {a["pid"] for a in attempts}=={north[0]["pid"],south["pid"]}
              and {a["label"] for a in attempts}=={"alpha"}, "unexpected process launch")
        gates=rows(wd/"policy.jsonl")
        check(all(g["empty_grants"] and g["allowed"] for g in gates), "unexpected grants/admission")
        ops=[g["op"] for g in gates if g["op"] not in {"list_agents","wait_agent"}]
        check(ops==["spawn_agent","spawn_agent","send_message","followup_task"], ops)
        print(json.dumps({"core_tree":"df224f14a01ac24aaa480e3d6ebd897963753366",
            "input_sha256":PINS,"scope":"native CLI plus 2 child stdio peers; fake model unused; synthetic JSONL",
            "peer_launches":2, "north_turns":3,"south_turns":1,
            "north_one_process_one_session_one_thread":True,
            "south_different_process_session_thread":True,
            "north_fallback_turns_fifo_and_history_associated":True,
            "south_history_contains_only_own_seed_at_entry":True,
            "all_policy_evaluations_empty_grants":True,
            "non_poll_admissions":ops, **read("proof")}, indent=2))
if __name__=="__main__":main()
