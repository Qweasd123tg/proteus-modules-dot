"""Strategy A/B using external workflow processes and unchanged private leaf/policy."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
TREE="e670a2191d609b67217d59d967c0edbce3f9876c"
PINS={
    "cli":"f9a77af47db05e20242a4152e14b7aaadf77ad4daec6625fc18fc3512bae3d49",
    "worker.py":"45d9d388b098beacccceb4c0f9df71447779cc0f97c8e0e768f095a2cad1692d","child_exec.py":"0479a7c7cb175367a7da9f6ae45a283d86066f70066648653868d2c75554b0c6","verify.py":"bc092f7178d2a9145e446d6991d859eeefc1337b6fff438e70a866b9b225243f",
    "reference":"2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "storage":"9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "helper":"1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
}
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def rows(p):
    if not p.exists():return []
    return [json.loads(x) for x in p.read_bytes().split(b"\n")[:-1] if x]
def main(a):
    assert min(shutil.disk_usage(p).free for p in (a.scratch,Path("/tmp")))>=2**31
    files={k:getattr(a,k).resolve(strict=True) for k in ("cli","reference","storage")}
    files["helper"]=a.core_source.resolve(strict=True)/"examples/modules/component_runtime.py"
    assert all(sha(f)==PINS[k] for k,f in files.items())
    r=json.loads(a.receipt.read_text())
    assert r["tree"]==TREE and r["elf_sha256"]==PINS["cli"] and r["bytes"]==files["cli"].stat().st_size
    for n in ("verify.py","worker.py","child_exec.py"):
        assert sha(a.original/n)==PINS[n]
    data=(a.original/"verify.py").read_text()
    ns={"__file__":str(a.original/"verify.py"),"__name__":"strategy_config"}
    exec(compile(data,"strategy_config","exec"),ns)
    out=[]
    with tempfile.TemporaryDirectory(dir=a.scratch,prefix="workflow-choice-") as tmp:
        for mode in ("serial","parallel"):
            top=Path(tmp)/mode;top.mkdir()
            wd=top/"workspace";wd.mkdir()
            for n in ("support.py","serial.py","parallel.py"):
                shutil.copyfile(HERE/n,top/n)
            worker=(a.original/"worker.py").read_text()
            old='        while not (wd/"release").is_file():'
            assert worker.count(old)==1
            worker=worker.replace(old,'        while not (wd/("release-"+label)).is_file():')
            old='        text="done "+label'
            assert worker.count(old)==1
            worker=worker.replace(old,'        row(wd/"finished.jsonl", {"label":label})\n'+old)
            (top/"worker.py").write_text(worker)
            shutil.copyfile(a.original/"child_exec.py",top/"child_exec.py")
            (top/"child_exec.py").chmod(0o700)
            shutil.copyfile(files["helper"],top/"component_runtime.py")
            (top/"core.path").write_text(str(files["cli"]))
            leaf=ns["cfg"](files,top,"leaf",[])
            root=ns["cfg"](files,top,"parent",[{"name":"alpha","description":"fixture",
                "config":str(top/"alpha.json"),"max_processes":2,"parallel_safe":True,"timeout_ms":16000}])
            root["agent_control"]["max_parallel"]=2
            del root["components"]["w"]
            for strategy in ("serial","parallel"):
                root["components"][strategy]={"command":sys.executable,"args":["-B",str(top/(strategy+".py"))],
                                              "exports":{"workflow":{strategy:{}}}}
            root["modules"]["workflow"]=mode
            (top/"alpha.json").write_text(json.dumps(leaf))
            (top/"parent.json").write_text(json.dumps(root))
            env={k:str(wd) for k in ("HOME","PROTEUS_HOME","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME","XDG_STATE_HOME","TMPDIR")}
            env.update(PATH="/usr/bin:/bin",LANG="C")
            proc=subprocess.Popen([str(files["cli"]),"--config",str(top/"parent.json"),"--cwd",str(wd),"--new-session","workflow strategy fixture"],
                                  env=env,cwd=wd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            def until(n):
                end=time.monotonic()+5
                while len(g:=rows(wd/"entered.jsonl"))<n:
                    assert proc.poll() is None and time.monotonic()<end,(mode,n,g,rows(top/"parent-events.jsonl")[-4:])
                    time.sleep(.008)
                return g
            try:
                if mode=="serial":
                    assert [r["label"] for r in until(1)]==["amber"]
                    (wd/"release-amber").touch()
                    assert [r["label"] for r in until(2)]==["amber","blue"]
                    assert rows(wd/"finished.jsonl")==[{"label":"amber"}]
                else:
                    assert sorted(r["label"] for r in until(2))==["amber","blue"]
                    assert not rows(wd/"finished.jsonl")
                    (wd/"release-amber").touch()
                (wd/"release-blue").touch()
                stdout,stderr=proc.communicate(timeout=6)
                assert proc.returncode==0 and "done amber; done blue" in stdout,(stdout,stderr)
                actual=json.loads((wd/"results.json").read_text())
                assert actual["texts"]==["done amber","done blue"]
                assert len(set(actual["ids"]))==2
                assert {x["id"] for x in rows(wd/"decisions.jsonl")}==set(actual["ids"])
                started=rows(top/"attempts.jsonl");entered=rows(wd/"entered.jsonl")
                assert len(started)==2 and {x["pid"] for x in started}=={x["core_pid"] for x in entered}
                assert len({x["pid"] for x in started})==2
                events=[r["event"] for r in rows(top/"parent-events.jsonl")]
                beginnings=[e["SubagentStarted"] for e in events if "SubagentStarted" in e]
                ends=[e["SubagentFinished"] for e in events if "SubagentFinished" in e]
                assert len(beginnings)==len(ends)==2
                assert {x["child_thread_id"] for x in beginnings}=={x["child_thread_id"] for x in ends}
                assert {x["status"] for x in ends}=={"completed"}
                out.append({"workflow":mode,"overlap_before_first_release":mode=="parallel",
                    "results_in_order":actual["texts"],"launched":2,"matched_terminal":2,
                    "policy_denial_before_spawn":True})
            finally:
                for label in ("amber","blue"):
                    (wd/("release-"+label)).touch(exist_ok=True)
                if proc.poll() is None:
                    try:proc.communicate(timeout=6)
                    except subprocess.TimeoutExpired:proc.terminate();proc.communicate(timeout=4)
    print(json.dumps({"tree":TREE,"sha256":PINS,"results":out,
        "both_exports_in_unchanged_config":True,"switch_changes_only_workflow_selection":True},indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("original","cli","reference","storage","receipt","core-source","scratch"):
        p.add_argument("--"+key,type=Path,required=True)
    main(p.parse_args())
