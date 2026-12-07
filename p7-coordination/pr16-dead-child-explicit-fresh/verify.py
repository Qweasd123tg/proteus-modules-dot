#!/usr/bin/env python3
"""Native continuity/fresh fallback witness. Run only in an isolated Linux scratch directory."""
import argparse
import select
import signal
import time
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT_SUMMARY = "P7 dead refused; fresh isolated"
BASE_TREE = "df224f14a01ac24aaa480e3d6ebd897963753366"
PINNED = {
    "cli": "341f261e522f307781631a4226e1c9896154c01a6f7a071b0382af1fabcf889b",
    "storage": "9d9f53def880ec0b309b8941c73b07fef5efa2184ba17a788481068d1f81be06",
    "reference": "2af9d4994ee715232d9464633a2fa8862278b0b7c9d35c5b50dc0809bad06a5c",
    "helper": "1605424f24d92086357e1a046cd9db41075eeb0fb80ffdb707d07165af162048",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def module_component(worker, slot, module_id):
    return {"command": sys.executable, "args": ["-B", str(worker)],
            "exports": {slot: {module_id: {}}}}


def config(worker, cli, reference, storage, selected, cfg, roles):
    return {
        "active_provider": "fake",
        "providers": {"fake": {"provider": "fake", "model": "fake-tool-model"}},
        "modules": {"workflow": selected, "policy": "choice_gate", "session_storage": "jsonl"},
        "components": {
            "probe": module_component(worker, "workflow", selected),
            "gate": module_component(worker, "policy", "choice_gate"),
            "test-model": {"command": str(reference), "exports": {"model": {"fake": {}}}},
            "test-storage": {"command": str(storage), "exports": {"session_storage": {"jsonl": {}}}},
        },
        "module_config": {"model": {"fake": {"implementation": "fake"}},
                          "workflow": {selected: cfg}},
        "agent_control": {"binary": str(cli), "max_depth": 2, "max_idle_processes": 1,
                          "surface": "task", "roles": roles},
    }


def write_json(path, content):
    path.write_text(json.dumps(content, sort_keys=True), encoding="utf-8")


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def wait_file(p, child, timeout):
    end = time.monotonic()+timeout
    while time.monotonic() < end:
        if p.is_file(): return
        if child.poll() is not None: raise RuntimeError(f"parent exited before {p.name}: {child.communicate()!r}")
        time.sleep(.02)
    raise TimeoutError(p.name)


def verify():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cli","storage","reference","core-source","scratch"):
        parser.add_argument("--"+name,required=True,type=pathlib.Path)
    o = parser.parse_args()
    cli,storage,reference=(getattr(o,k).resolve(strict=True) for k in ("cli","storage","reference"))
    helper=o.core_source.resolve()/"examples/modules/component_runtime.py"
    for k,v in {"cli":cli,"storage":storage,"reference":reference,"helper":helper}.items():
        check(digest(v)==PINNED[k],f"wrong input: {k}")
    with tempfile.TemporaryDirectory(dir=o.scratch.resolve(strict=True),prefix="closed-p7-") as raw:
        top=pathlib.Path(raw); wd=top/"work"; wd.mkdir(mode=0o700)
        worker=top/"worker.py"; launch=top/"child_exec.py"
        for f in (worker,launch): shutil.copyfile(HERE/f.name,f)
        shutil.copyfile(helper,top/helper.name); launch.chmod(0o700)
        (top/"core.path").write_text(str(cli)); (top/"attempts.jsonl").touch()
        role=top/"alpha.json"; parent=top/"driver.json"
        write_json(role,config(worker,launch,reference,storage,"leaf",{"label":"alpha"},[]))
        write_json(parent,config(worker,launch,reference,storage,"choice",{},[
            {"name":"alpha","description":"synthetic role","config":str(role),"timeout_ms":15000}]))
        env={k:str(wd) for k in ("HOME","TMPDIR","PROTEUS_HOME","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_STATE_HOME","XDG_DATA_HOME")}
        env.update(PATH="/usr/bin:/bin",LANG="C")
        proc=subprocess.Popen([str(cli),"--config",str(parent),"--cwd",str(wd),"--new-session","run dead witness"],
             env=env,cwd=wd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            wait_file(wd/"ready",proc,18)
            leaf,=rows(wd/"leaves.jsonl"); attempt,=rows(top/"attempts.jsonl")
            pid=leaf["pid"]
            check(type(pid) is int and pid>1 and attempt=={"label":"alpha","pid":pid},"not the unique owned leaf")
            fd=os.pidfd_open(pid)
            try:
                pp=pathlib.Path(f"/proc/{pid}")
                status=(pp/"status").read_text().splitlines()
                ppid=int(next(line.split()[1] for line in status if line.startswith("PPid:")))
                ancestor=ppid; ancestry=[]
                while ancestor > 1 and ancestor not in ancestry and len(ancestry) < 8:
                    ancestry.append(ancestor)
                    st={x.split(':',1)[0]:x.split(':',1)[1].strip() for x in pathlib.Path(f"/proc/{ancestor}/status").read_text().splitlines() if ":" in x}
                    if ancestor==proc.pid or int(st["Tgid"])==proc.pid: break
                    ancestor=int(st["PPid"])
                else: raise RuntimeError(f"refuse unrelated process: {ancestry}, parent {proc.pid}")
                check(os.path.samefile(pp/"exe",cli), "wrong child binary")
                argv=(pp/"cmdline").read_bytes().decode().split("\0")
                check(argv[argv.index("--config")+1]==str(role) and argv[argv.index("--cwd")+1]==str(wd),"not isolated")
                poll=select.poll(); poll.register(fd,select.POLLIN)
                check(not poll.poll(0),"child already dead")
                signal.pidfd_send_signal(fd,signal.SIGTERM)
                check(bool(poll.poll(5000)),"exact synthetic child did not exit")
            finally: os.close(fd)
            (wd/"exited").touch()
            out,err=proc.communicate(timeout=20)
            check(proc.returncode==0 and ROOT_SUMMARY in out,f"parent: {proc.returncode}, {out[-2000:]} {err[-2000:]}")
        finally:
            if proc.poll() is None: proc.terminate(); proc.communicate(timeout=5)
        leaves=rows(wd/"leaves.jsonl")
        check([l["label"] for l in leaves]==["A","B"] and len({l["pid"] for l in leaves})==2,"actual children")
        check(rows(top/"attempts.jsonl")==[{"label":"alpha","pid":l["pid"]} for l in leaves],"launch count")
        s,=rows(wd/"summary.jsonl")
        check([s["a"][0],s["b"][0]]==[l["sid"] for l in leaves],"durable session id vs parent receipt")
        check(len({l["thread"] for l in leaves})==2 and s["a"][1]!=s["b"][1],"distinct physical and logical thread identities across children")
        gates=rows(wd/"gate.jsonl")
        check(gates==[{"label":l,"allow":a,"had_task_id":i,"grants":[]} for l,a,i in
            [("A",True,False),("stale",True,True),("denied",False,False),("B",True,False)]],"current policy")
        return {"core_tree":BASE_TREE,"input_sha256":PINNED,"native":"ordinary CLI with child Core",
            "a_returned_live_resumable_handle":True,"a_exit_before_retry":"verified pinned pidfd readable",
            "stale_error":s["stale_error"],"launches_before_explicit_fresh":1,"total_child_launches":2,
            "b_distinct_session_and_thread":True,"durable_session_matched_across_leaf_and_parent":True,"distinct_logical_handles":True,"distinct_physical_root_threads":True,
            "b_history_at_entry":"one admitted user message with exactly the explicit summary",
            "admission":gates,"limits":"Empty initial grants; non-empty previously granted rights and durable same-child recovery not exercised."}

if __name__ == "__main__": print(json.dumps(verify(),indent=2))
