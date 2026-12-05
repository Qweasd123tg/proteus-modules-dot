#!/usr/bin/env python3
"""Candidate-only native gate: honor expected input after durable H1 and H2."""
import argparse, copy, json, os, re, shutil, signal, subprocess, sys, tempfile
from pathlib import Path

from gate_base import (CORE_SHA, Monitor, digest, env, equivalent, mkdir, need,
                       physical, result, sha, snapshot, starttick)

WORKER_SHA="7904f6388b21f1677cc0f706189adcc4b939e17c710edf9b96dd50f010e560dc"
BASE_SHA="c8e98b65eb5b72c8580f021f3bf121df1fabf759bc39446524ea3bc07688feb6"
OLD="5,-4,10,0"
NEW="5,-4,10,1"
UNCONFIRMED="event already reserved; outcome unconfirmed; no retry"
CONFLICT="event identity conflicts with the committed input"

def call(exe,worker,root,home,kind,stage,work,*,values=OLD,epipe=False,verb="run"):
    trace=work/(stage+".wire.json");shim=work/(stage+"-bridge")
    mark=exe.parent/(stage+".before_worker")
    module=Path(__file__).with_name("gate_base.py").resolve()
    shim.write_text("#!"+sys.executable+"\nimport os,sys\n"
                    +"with open("+repr(str(mark))+",'ab'): pass\n"
                    +"os.execv(sys.executable,[sys.executable,'-B',"+repr(str(module))
                    +",'--bridge',"+repr(str(worker))+","+repr(str(trace))+"])\n")
    shim.chmod(0o700)
    cmd=[str(exe),"--root",str(root),"--store-worker",str(shim),"--store-format",
         kind+"-execution-log",verb,"--source","h1-duplicate-check","--event","unchanged"]
    if verb=="run":
        cmd+=["--implementation","fold","--values="+values]
    if epipe: cmd+=["--emit-admission"]
    monitor=Monitor(exe.parent,0x20)
    w=None
    try:
        if epipe: r,w=os.pipe();os.close(r)
        p=subprocess.Popen(cmd,cwd=home,env=env(home),stdin=subprocess.DEVNULL,
                           stdout=w if epipe else subprocess.PIPE,
                           stderr=subprocess.PIPE,start_new_session=True)
        ticks=starttick(p.pid)
        if w is not None: os.close(w); w=None
        try: out,err=p.communicate(timeout=18)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=5);raise
        opens=[n for _,n in monitor.drain() if n in {exe.name,mark.name}]
    finally:
        if w is not None: os.close(w)
        monitor.close()
    need(trace.exists(),f"bridge produced no trace code={p.returncode} stderr={err!r}")
    wire=json.loads(trace.read_bytes())
    need(not list(home.iterdir()),"writes outside synthetic event store")
    return dict(code=p.returncode,stdout=(out or b"").decode(),stderr=err.decode(),
                opens=[("before_worker" if n==mark.name else n) for n in opens],
                pid=[p.pid,ticks],protocol=wire)

def unchanged(root,kind,oldpath,oldheader,oldrows,before):
    path,header,rows=physical(root,kind)
    stat=lambda p:(p.stat().st_dev,p.stat().st_ino)
    need(path==oldpath and stat(path)==before["inode"] and header==oldheader and rows==oldrows
         and equivalent(snapshot(root),before["snapshot"]),
         "the read-only/duplicate path changed durable bytes, inode or projection")

def trial(exe,worker,home,kind,base):
    root=mkdir(base/"h1")
    seed=call(exe,worker,root,home,kind,kind+"-seed-h1",base,epipe=True)
    no_compute=["host","before_worker"]
    error="event admitted; could not write admission notice; no dispatch or retry"
    need(seed["code"]>0 and not seed["stdout"] and
         error in seed["stderr"] and "Broken pipe (os error 32)" in seed["stderr"]
         and seed["opens"]==no_compute,
         "H1 did not end after acknowledged admission and before compute: "+repr(seed))
    result(seed["protocol"],("initialize",),bridged=True)
    init=seed["protocol"]["frames"][0]["request"]["params"]["exports"][0]["module_config"]
    p,h,rows=physical(root,kind)
    need(rows==[(1,init["binding"]["admission"]["operation_id"],init["admission"])]
         and rows[0][2]["fact"]["input_sha256"]==sha(b'{"values":[5,-4,10,0]}'),
         "not a physically verified H1 for OLD")
    snap={"snapshot":snapshot(root),"inode":(p.stat().st_dev,p.stat().st_ino)}
    checks={}
    for label,v,verb in (("same",OLD,"run"),("changed",NEW,"run"),("show",OLD,"show")):
        rec=call(exe,worker,root,home,kind,kind+"-h1-"+label,base,values=v,verb=verb)
        need(rec["code"]>0 and not rec["stdout"] and rec["opens"]==no_compute,
             "candidate unexpectedly ran computation or returned a result")
        frames=rec["protocol"]["frames"]
        need([m["request"]["method"] for m in frames]==["initialize","accepted"] and
             "result" in frames[0]["response"],"changed candidate read protocol")
        req=frames[1]["request"]["params"]["params"]
        if verb=="run":
            text=','.join(v.split(','))
            want=sha(('{"values":['+text+']}').encode())
            need(req.get("expected_input_sha256")==want,"duplicate read lacked exact input digest")
        else:
            need("expected_input_sha256" not in req,"show changed legacy query shape")
        if label=="changed":
            need(CONFLICT in rec["stderr"] and UNCONFIRMED not in rec["stderr"] and
                 frames[1]["response"]["error"]["code"]==-32000,
                 "changed input not recognized as actual worker conflict after H1")
        else:
            need(UNCONFIRMED in rec["stderr"] and CONFLICT not in rec["stderr"] and
                 frames[1]["response"]["result"]=={"state":"unconfirmed"},
                 "same-input H1 or show changed expected status")
        unchanged(root,kind,p,h,rows,snap)
        checks[label]=rec
    # Stock control H2 OLD; compare its changed-input status. Separately run
    # NEW under that same new synthetic root type to verify its valid output.
    ctrl=mkdir(base/"h2")
    run=call(exe,worker,ctrl,home,kind,kind+"-seed-h2",base)
    need(run["code"]==0 and run["opens"]==no_compute+["host"] and not run["stderr"]
         and json.loads(run["stdout"])["receipt"]["accepted"]["result"]==
         {"count":4,"min":-4,"max":10,"sum":11}, "H2 old-input control failed or exec ordering ambiguous")
    result(run["protocol"],("initialize","append_accepted"),bridged=True)
    p2,h2,rows2=physical(ctrl,kind)
    snap2={"snapshot":snapshot(ctrl),"inode":(p2.stat().st_dev,p2.stat().st_ino)}
    h2changed=call(exe,worker,ctrl,home,kind,kind+"-h2-change",base,values=NEW)
    need(h2changed["code"]>0 and not h2changed["stdout"] and h2changed["opens"]==no_compute
         and CONFLICT in h2changed["stderr"] and UNCONFIRMED not in h2changed["stderr"],
         "H2 changed-input control did not report explicit conflict")
    h2frame=h2changed["protocol"]["frames"][-1]
    need(h2frame["request"]["method"]=="accepted" and h2frame["response"]["error"]["code"]==-32000,
         "H2 input mismatch did not come from authenticated worker status")
    same=call(exe,worker,ctrl,home,kind,kind+"-h2-same",base)
    need(same["code"]==0 and same["stdout"]==run["stdout"] and same["opens"]==no_compute,
         "H2 identical duplicate did not return exact prior receipt")
    unchanged(ctrl,kind,p2,h2,rows2,snap2)
    fresh=mkdir(base/"fresh-changed")
    ok=call(exe,worker,fresh,home,kind,kind+"-fresh-change",base,values=NEW)
    need(ok["code"]==0 and ok["opens"]==no_compute+["host"] and not ok["stderr"]
         and json.loads(ok["stdout"])["receipt"]["accepted"]["result"]==
         {"count":4,"min":-4,"max":10,"sum":12}, "changed input is not valid or exec ordering ambiguous")
    pids=[tuple(r["protocol"]["pid"]) for r in (seed,*checks.values(),run,h2changed,same,ok)]
    need(len(set(pids))==len(pids),"not independent SDK worker processes")
    return dict(h1_seed=seed,h1_repeats=checks,h1_bytes_and_inode_unchanged=True,
                h1_physical=rows, h2_seed=run,h2_changed=h2changed,h2_same=same,
                h2_bytes_and_inode_unchanged=True, changed_valid_new_log=ok,
                unique_sdk_workers=len(pids))

def main():
    ap=argparse.ArgumentParser();ap.add_argument("core",type=Path)
    ap.add_argument("worker",type=Path);ap.add_argument("receipt",type=Path)
    ap.add_argument("--core-sha",required=True);ap.add_argument("--worker-sha",required=True)
    ap.add_argument("--core-tree",required=True);ap.add_argument("--worker-tree",required=True)
    ap.add_argument("--scratch",type=Path,default=Path(tempfile.gettempdir()))
    a=ap.parse_args()
    need(all(re.fullmatch(r"[a-f0-9]{64}",x) for x in (a.core_sha,a.worker_sha)),"expected binary SHA-256 digests")
    h,w=a.core.resolve(strict=True),a.worker.resolve(strict=True)
    need(digest(h)==a.core_sha and digest(w)==a.worker_sha
         and digest(Path(__file__).with_name("gate_base.py"))==BASE_SHA,"unverified binary/base")
    workspace=a.scratch.resolve(strict=True)
    need(shutil.disk_usage(workspace).free >= 1024**3 and shutil.disk_usage("/tmp").free >= 512*1024**2,
         "not enough scratch margin for bounded test")
    with tempfile.TemporaryDirectory(prefix="h1-proof-",dir=workspace) as s:
        base=Path(s)
        hostdir=mkdir(base/"exe");exe=hostdir/"host";shutil.copy2(h,exe);exe.chmod(0o700)
        home=mkdir(base/"home")
        cases={kind:trial(exe,w,home,kind,mkdir(base/kind)) for kind in ("sqlite","jsonl")}
        need(digest(exe)==digest(h)==a.core_sha and digest(w)==a.worker_sha,"binary changed")
    r=dict(contract_scope="synthetic private ExecutionLog/v1, no product changes, not an automatic retry",
           source_trees=dict(core=a.core_tree,worker=a.worker_tree),binary_sha256=dict(core=a.core_sha,worker=a.worker_sha),
           baseline_harness_sha256=BASE_SHA,cases=cases)
    with a.receipt.open("x") as f: json.dump(r,f,sort_keys=True,indent=2);f.write("\n")
    print("Both backends: H1 and H2 distinguish changed input without redispatch; exact H2 receipt stable")
    return 0
if __name__=="__main__":sys.exit(main())
