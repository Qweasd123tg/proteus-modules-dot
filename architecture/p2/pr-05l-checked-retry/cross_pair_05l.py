#!/usr/bin/env python3
"""05l native wire compatibility, no account/config or non-synthetic files."""
import argparse, json, os, re, shutil, signal, sqlite3, subprocess, sys, tempfile
from contextlib import closing
from pathlib import Path
from gate_base import (CORE_SHA as OLD_CORE_SHA, Monitor, SDK, TARGET, canonical,digest, env,
                       equivalent, get_cfg, identity, mkdir, need, physical, result, sha, snapshot)
OLD_WORKER_SHA="7904f6388b21f1677cc0f706189adcc4b939e17c710edf9b96dd50f010e560dc"
OLD_CORE_TREE="3275258e8e061b4217f98dfbb28e4c2e8188773f"
OLD_WORKER_TREE="86837f03902e7485e1c0d383328428ce380e97d3"
NEW_CORE_TREE="98a6c52560be4fa98700363aada25b6c2f340c78"
NEW_WORKER_TREE="607b64a791e41b4ca52daed75753640c99651209"
HELPER_SHA="c8e98b65eb5b72c8580f021f3bf121df1fabf759bc39446524ea3bc07688feb6"
OLD="5,-4,10,0"
NEW="5,-4,10,1"
UNCONFIRMED="event already reserved; outcome unconfirmed; no retry"
H1_EPIPE="event admitted; could not write admission notice; no dispatch or retry"
COMPUTED={"count":4,"min":-4,"max":10,"sum":11}
LEGACY="1"
SELECTORS={LEGACY,"jsonl-execution-log-v1","sqlite-execution-log-v1"}

def bridge(worker,trace):
    # Capture genuine host selection and each unmodified frame. No rewritten
    # input digest, replies, method, or read/modify/write fallback.
    fmt=os.environ[TARGET]; need(fmt in SELECTORS,"unexpected hidden format selection")
    def seal(sdk,rc,err):
        p=trace.with_suffix(".tmp")
        p.write_bytes(canonical(dict(selector=fmt,pid=sdk.pid,frames=sdk.frames,code=rc,stderr=err)))
        p.replace(trace)
    with SDK(worker,Path.cwd(),{TARGET:fmt}) as sdk:
        for raw in sys.stdin.buffer:
            reply=sdk.exchange_raw(raw)
            if reply is None: break
            seal(sdk,None,"")
            sys.stdout.buffer.write(reply);sys.stdout.buffer.flush()
        rc,err=sdk.finish();seal(sdk,rc,err)
        if err: sys.stderr.write(err)
        return 0 if rc==0 else 1

def call(exe,w,root,home,logs,mode,stage,verb,values=OLD,epipe=False):
    trace=logs/(stage+".json");shim=logs/(stage+"-shim")
    mark=exe.parent/(stage+".begin")
    shim.write_text("#!"+sys.executable+"\nimport os,sys\n"+
                    "with open("+repr(str(mark))+",'ab'): pass\n"+
                    "os.execv(sys.executable,[sys.executable,'-B',"+repr(str(Path(__file__).resolve()))+
                    ",'--bridge',"+repr(str(w))+","+repr(str(trace))+"])\n")
    shim.chmod(0o700)
    cmd=[str(exe),"--root",str(root),"--store-worker",str(shim)]
    if mode is not None: cmd+=["--store-format",mode]
    cmd += [verb,"--source","private-05l-cross-pair","--event","canonical"]
    if verb=="run":cmd+=["--implementation","fold","--values="+values]
    if epipe:cmd+=["--emit-admission"]
    mon=Monitor(exe.parent,0x20); fd=None
    try:
        if epipe:
            r,fd=os.pipe();os.close(r)
        child=subprocess.Popen(cmd,cwd=home,env=env(home),stdin=subprocess.DEVNULL,
              stdout=fd if fd is not None else subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        if fd is not None: os.close(fd);fd=None
        try: stdout,stderr=child.communicate(timeout=12)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid,signal.SIGKILL);child.communicate(timeout=4);raise
        opens=["before_worker" if n==mark.name else "host" for _,n in mon.drain() if n in (exe.name,mark.name)]
    finally:
        if fd is not None:os.close(fd)
        mon.close()
    need(trace.exists() and not list(home.iterdir()),"missing transparent SDK trace or stray HOME effects: "+stderr.decode())
    data=json.loads(trace.read_bytes())
    need(data["selector"]==(LEGACY if mode is None else mode+"-v1"),"Core selected an unrequested worker")
    cfg=get_cfg(data["frames"][0]["request"])
    need(cfg["format"]==("sqlite-aggregate/v1" if mode is None else mode+"/v1"), "wire selector != worker initialization")
    return dict(code=child.returncode,out=stdout or b"",err=stderr.decode(),opens=opens,wire=data)

def check_read(r,fmt,expected_params):
    f=r["wire"]["frames"]
    need(r["opens"]==["host","before_worker"] and [m["request"]["method"] for m in f]==["initialize","accepted"],
         "checked read retried, dispatched, repaired or called another port")
    cfg=get_cfg(f[0]["request"])
    need(cfg["format"]==fmt and cfg["mode"]=="open_existing" and cfg.get("admission") is None and
         "result" in f[0]["response"] and f[0]["response"]["result"]["exports"][0]["slot"]=="record_store",
         "unexpected create/admission/wire handshake on a read")
    req=f[1]["request"]["params"]["params"]
    need(req==expected_params,"wire changed: "+repr(req))
    return f[1]["response"]

def record_key(seed):
    cfg=get_cfg(seed["wire"]["frames"][0]["request"])
    if "binding" in cfg:
        return cfg["binding"]["completion"]["operation_id"]
    return seed["wire"]["frames"][-1]["request"]["params"]["params"]["operation_id"]

def pinned_state(root,fmt):
    p,h,rows=physical(root,fmt)
    return p,h,rows,identity(p),snapshot(root)

def audit(root,fmt,expected):
    n=pinned_state(root,fmt)
    need(n[:4]==expected[:4] and equivalent(n[4],expected[4]),"mixed read changed physical format, rows, inode or durable bytes")

def h1_h2(exes,workers,home,area,backend):
    mode=backend+"-execution-log"; fmt=mode+"/v1"
    roots={}; proofs={}
    for state in ("h1","h2"):
        r=mkdir(area/state); l=mkdir(area/(state+"-logs"))
        seed=call(exes["old"],workers["old"],r,home,l,mode,"seed-old-old","run",epipe=state=="h1")
        expect_no_compute=["host","before_worker"]
        if state=="h1":
            need(seed["code"]>0 and not seed["out"] and H1_EPIPE in seed["err"] and
                 "Broken pipe (os error 32)" in seed["err"] and seed["opens"]==expect_no_compute,
                 "missing real persisted H1 before dispatch")
            result(seed["wire"],("initialize",),bridged=True)
        else:
            need(seed["code"]==0 and not seed["err"] and seed["opens"]==expect_no_compute+["host"],
                 "missing old/old compute and H2")
            receipt=result(seed["wire"],("initialize","append_accepted"),bridged=True)
            need(receipt["sequence"]==2 and receipt==json.loads(seed["out"])["receipt"] and
                 receipt["accepted"]["result"]==COMPUTED,"wrong H2 control result")
        state_before=pinned_state(r,backend)
        need([x[0] for x in state_before[2]]==([1] if state=="h1" else [1,2]),
             "unexpected persisted head")
        cfg=get_cfg(seed["wire"]["frames"][0]["request"])
        h1=cfg["admission"]
        need(state_before[2][0]==(1,cfg["binding"]["admission"]["operation_id"],h1) and
             h1["fact"]["input_sha256"]==sha(b'{"values":[5,-4,10,0]}'),
             "physical H1 does not match bound seed")
        key=record_key(seed); unbound={"operation_id":key}
        if state=="h2":
            h2=seed["wire"]["frames"][1]["request"]["params"]["params"]["row"]
            need(state_before[2][1]==(2,key,h2) and h2["fact"]["candidate"]==receipt["accepted"],
                 "physical H2 does not match bound seed")
        workers_seen={tuple(seed["wire"]["pid"])}
        legs=[("old","old")] if "new" not in exes else [("old","new"),("new","old")]
        checks={}
        for c,w in legs:
            label=c+"-core-"+w+"-worker"
            rec=call(exes[c],workers[w],r,home,l,mode,label+"-show","show")
            response=check_read(rec,fmt,unbound)
            workers_seen.add(tuple(rec["wire"]["pid"]))
            if state=="h1":
                need(rec["code"]>0 and not rec["out"] and UNCONFIRMED in rec["err"] and
                     response["result"]=={"state":"unconfirmed"},"mixed unbound H1 unexpectedly returns result or altered status")
            else:
                need(rec["code"]==0 and rec["out"]==seed["out"] and not rec["err"] and
                     response["result"]=={"state":"verified_accepted","receipt":receipt},
                     "mixed unbound H2 did not return exact original receipt")
            audit(r,backend,state_before)
            checks[label]=dict(show_preserved=True,unbound_wire_unchanged=True,no_dispatch=True)
            if c=="new":
                for case,values in (("same",OLD),("changed",NEW)):
                    rec=call(exes[c],workers[w],r,home,l,mode,label+"-run-"+case,"run",values)
                    workers_seen.add(tuple(rec["wire"]["pid"]))
                    exact=sha(('{"values":['+values+']}').encode())
                    rr=check_read(rec,fmt,dict(unbound,expected_input_sha256=exact))
                    er=rr.get("error",{}); error=json.dumps(er)+rec["err"]
                    need(rec["code"]>0 and not rec["out"] and er.get("code")==-32000 and "unknown field" in error and
                         "expected_input_sha256" in error and "result" not in rr and
                         UNCONFIRMED not in rec["err"],"old strict read DTO did not explicitly reject bound digest: "+repr(er))
                    audit(r,backend,state_before)
                    checks[label][case+"_bound_duplicate_fail_closed"]=True
                    checks[label]["parser_error_code"]=er["code"]
        count=1+len(legs)+(2 if "new" in exes else 0)
        need(len(workers_seen)==count,"worker reuse under a purported cold read")
        proofs[state]=dict(**checks,physical_rows=len(state_before[2]),unchanged_format_inode_and_bytes=True)
    return proofs

def legacy_state(root):
    only,=root.rglob("records.sqlite")
    with tempfile.TemporaryDirectory(prefix="05l-legacy-copy-") as d:
        path=Path(d)/only.name;shutil.copy2(only,path)
        wal=only.with_name(only.name+"-wal")
        if wal.exists():shutil.copy2(wal,Path(str(path)+"-wal"))
        with closing(sqlite3.connect(path)) as db:
            formats=db.execute("SELECT format,head FROM record_store_identity").fetchall()
            seq=db.execute("SELECT sequence FROM journal ORDER BY sequence").fetchall()
            need(db.execute("PRAGMA quick_check").fetchone()==("ok",),"legacy physical DB corrupt")
            need(formats==[("sqlite-aggregate/v1",1)] and seq==[(1,)],"legacy physical schema/format/head changed")
    return only,identity(only),snapshot(root)

def legacy(exes,workers,home,area):
    r=mkdir(area/"root");l=mkdir(area/"logs")
    seed=call(exes["old"],workers["old"],r,home,l,None,"legacy-seed","run")
    fmt="sqlite-aggregate/v1"
    rc=result(seed["wire"],("initialize","append_accepted"),bridged=True)
    need(seed["code"]==0 and not seed["err"] and seed["opens"]==["host","before_worker","host"] and
         rc["sequence"]==1 and rc==json.loads(seed["out"])["receipt"] and rc["accepted"]["result"]==COMPUTED,
         "legacy default seed not the old one-result path")
    old=legacy_state(r); params={"operation_id":record_key(seed)}
    legs=[("old","old")] if "new" not in exes else [("old","new"),("new","old")]
    rr={}
    for a,b in legs:
        tag=a+"-core-"+b+"-worker"
        for verb in ("show","run"):
            out=call(exes[a],workers[b],r,home,l,None,tag+"-"+verb,verb)
            reply=check_read(out,fmt,params)
            need(out["code"]==0 and out["out"]==seed["out"] and not out["err"] and
                 reply["result"]=={"state":"verified_accepted","receipt":rc},"legacy unbound read differed")
            now=legacy_state(r)
            need(now[:2]==old[:2] and equivalent(now[2],old[2]),"legacy default path silently changed physical store")
        changed=call(exes[a],workers[b],r,home,l,None,tag+"-run-changed","run",NEW)
        reply=check_read(changed,fmt,params)
        need(changed["code"]>0 and not changed["out"] and
             "event identity conflicts with the committed input" in changed["err"] and
             reply["result"]=={"state":"verified_accepted","receipt":rc},
             "legacy changed-input guard did not continue to reject only at the host")
        now=legacy_state(r)
        need(now[:2]==old[:2] and equivalent(now[2],old[2]),"legacy changed duplicate mutated the store")
        rr[tag]=dict(original_show_and_exact_retry=True,changed_input_rejected_as_before=True,unbound_no_dispatch=True)
    return dict(**rr,selector=LEGACY,physical_rows=1,unchanged_format_inode_and_bytes=True)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--old-core",type=Path,required=True);a.add_argument("--old-worker",type=Path,required=True)
    a.add_argument("--new-core",type=Path);a.add_argument("--new-core-sha")
    a.add_argument("--new-worker",type=Path);a.add_argument("--new-worker-sha")
    a.add_argument("--scratch",type=Path,default=Path("/tmp"))
    a.add_argument("--baseline-only",action="store_true")
    a=a.parse_args()
    k=dict(old_core=(a.old_core,OLD_CORE_SHA),old_worker=(a.old_worker,OLD_WORKER_SHA))
    if a.baseline_only:
        need(not any((a.new_core,a.new_core_sha,a.new_worker,a.new_worker_sha)),"do not submit candidate pins in baseline-only run")
    else:
        need(all((a.new_core,a.new_core_sha,a.new_worker,a.new_worker_sha)),"candidate binaries and SHA pins required")
        k.update(new_core=(a.new_core,a.new_core_sha),new_worker=(a.new_worker,a.new_worker_sha))
    def verify():
        need(digest(Path(__file__).with_name("gate_base.py"))==HELPER_SHA,"helper not the reviewed byte-identical wire code")
        for p,s in k.values():
            need(re.fullmatch("[0-9a-f]{64}",s) and digest(p)==s, "wrong pinned native binary")
        need(len(set(s for p,s in k.values()))==len(k),"requires actual distinct native binaries")
    verify()
    need(shutil.disk_usage(a.scratch).free>=536*1024**2 and shutil.disk_usage("/workspace").free>=2*1024**3,
         "insufficient safe scratch floor")
    with tempfile.TemporaryDirectory(prefix="05l-compat-",dir=a.scratch) as td:
        base=Path(td);home=mkdir(base/"home");exes={};workers={}
        for role in tuple(k):
            v,part=role.split("_",1);p,s=k[role]
            if part=="core":
                x=mkdir(base/role)/"host";shutil.copy2(p,x);x.chmod(0o700)
                need(digest(x)==s,"stable private observation copy differs")
                exes[v]=x
            else: workers[v]=p.resolve(strict=True)
        proof={b:h1_h2(exes,workers,home,mkdir(base/b),b) for b in ("sqlite","jsonl")}
        proof["legacy_default"]=legacy(exes,workers,home,mkdir(base/"default"))
        need(all(digest(exes[x])==k[x+"_core"][1] for x in exes),"observed host copy changed during trial")
    verify()
    trees={"old_core":OLD_CORE_TREE,"old_worker":OLD_WORKER_TREE}
    if not a.baseline_only:trees.update(new_core=NEW_CORE_TREE,new_worker=NEW_WORKER_TREE)
    print(json.dumps(dict(baseline_only=a.baseline_only, source_trees=trees,
                          binary_sha256={role:s for role,(p,s) in k.items()},results=proof,
                          no_public_abi_or_user_data_touched=True),sort_keys=True,indent=2))
if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--bridge":
        sys.exit(bridge(Path(sys.argv[2]),Path(sys.argv[3])))
    main()
