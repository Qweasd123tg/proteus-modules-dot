#!/usr/bin/env python3
"""Check native module refusal only in isolated, shared-nothing synthetic roots."""
import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import cancel_check as cc
import process_gate as pg
from process_gate import Driver, Inotify, TYPED, calls, durable_snapshot, filehash, need, physical, private, ro_result, sha, snapshot


def wait_marker(path, host):
    limit=time.monotonic()+2.2
    while not path.exists():
        need(host.poll() is None and time.monotonic()<limit,"no genuine provider method marker")
        time.sleep(.002)


def store_shim(path, args):
    def py(s):
        return repr(str(s))
    path.write_text("#!"+str(Path(sys.executable).resolve())+
                    "\nimport sys\nsys.dont_write_bytecode=True\nsys.path.insert(0,"+
                    py(Path(__file__).resolve().parent)+")\nfrom process_gate import bridge\nbridge(*"+
                    repr(tuple(map(str,args))+(None,))+")\n")
    path.chmod(0o700)


def clone(p, where):
    shutil.copy2(p,where);where.chmod(0o700)
    need(filehash(where)==filehash(p),"witness executable digest changed")
    return where


def refusal(host, sealed, worker, fmt, base):
    watch=private(base/"watch")
    exe=clone(sealed,watch/"host")
    drv=Driver(exe,worker,watch,private(base/"drive"))
    trace,shim=base/"trace.jsonl",base/"store-shim"
    store_shim(shim,(worker,trace,drv.root,watch,fmt))
    cmd=[str(exe),"--root",str(drv.root),"--store-worker",str(shim),"--store-format",fmt,
         "run","--source","dual-fixture","--event","same","--implementation","fold","--values=5,-4,10,0"]
    env={k:str(drv.home) for k in ("HOME","TMPDIR","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","XDG_DATA_HOME")}
    observation=Inotify(watch)
    p=None
    try:
        p=subprocess.Popen(cmd,cwd=drv.home,env=dict(env,LANG="C",PATH=os.defpath),start_new_session=True,
                           stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        marker=watch/"provider-entered"
        wait_marker(marker,p)
        anchor=cc.capture(pg,drv.root,fmt)
        w=cc.live_provider(marker,anchor,exe,p.pid)
        pre=durable_snapshot(snapshot(drv.root),fmt)
        (watch/"provider-release").touch(exist_ok=False)
        out,err=p.communicate(timeout=6)
        need(p.returncode==1 and not out,"module refusal emitted success/receipt")
        need(b"calculation.aggregate returned an error: JSON-RPC error -32000:" in err and
             b"PROTEUS_FIXTURE_DOMAIN_REFUSAL_05I: fold rejected canonical batch" in err and
             b"timed out" not in err and b"lost its component" not in err,
             "refusal did not take the actual host Module(error) branch: "+repr(err[-1024:]))
        n=cc.verify_attempt_count(observation.drain())
    finally:
        if p is not None and p.poll() is None:
            os.killpg(p.pid,signal.SIGKILL)
            p.communicate(timeout=4)
        observation.close()
    events=list(map(json.loads,trace.read_text().splitlines()))
    need(calls(events)==[("create_new","initialize")] and
         sum(e["t"]=="physical_H1" for e in events)==1 and
         not any(e["t"]=="gate_failure" for e in events),
         "refusal attempted final append or no actual H1")
    cc.check_h1(pg,drv.root,anchor)
    need(durable_snapshot(snapshot(drv.root),fmt)==pre and not list(drv.home.iterdir()),
         "execution refusal changed durable H1 or wrote to synthetic home")
    # Cold commands use the exact original host, same watched basename.
    clone(host,watch/"clean").replace(exe)
    c=cc.verify_cold(pg,drv,anchor)
    out,retry,opens=drv.cli(fmt,verb="run",imp="sorted",fail=True)
    need(not out and opens==["host"] and durable_snapshot(snapshot(drv.root),fmt)==pre,
         "same identity bypassed refusal when binding changed")
    cc.read_event_check(retry,fmt)
    cc.check_h1(pg,drv.root,anchor)
    return dict(native_provider_method=w["method"],module_error=True,outcome="H1/unconfirmed",
                provider_execs=[n]+[x["provider_execs"] for x in c["cold_reads"]]+[0],
                changed_binding_same_id_read_only=True,
                signal_or_timeout=False,validated_input_sha256=w["input_sha256"],
                physical_h1_sha256=anchor["row_sha256"],stderr_sha256=sha(err))


def controls(sealed, worker, fmt, base):
    watch=private(base/"positive-watch")
    exe=clone(sealed,watch/"host")
    d=Driver(exe,worker,watch,private(base/"positive-drive"))
    _,events,opens=d.cli(fmt,verb="run",imp="sorted",invalid=True,fail=True)
    need(not events and opens==["host"] and not list(d.root.iterdir()),
         "invalid input reached admission or provider")
    out,events,opens=d.cli(fmt,verb="run",imp="sorted")
    need(opens==["host","admitted","host","terminal"] and calls(events)==
         [("create_new","initialize"),("create_new","append_accepted")],
         "non-refusing implementation did not complete one native run")
    need(not (watch/"provider-entered").exists() and json.loads(out)["receipt"]["accepted"]==TYPED,
         "sorted same-input control result incorrect")
    rows=physical(d.root,fmt)
    need([x[0] for x in rows]==[1,2] and rows[0][2]["fact"]["implementation"]=="sorted"
         and rows[1][2]["fact"]["candidate"]==TYPED,"sorted test did not commit expected outcome")
    before=durable_snapshot(snapshot(d.root),fmt)
    for verb in ("show","run"):
        again,e,w=d.cli(fmt,verb=verb,imp="sorted")
        need(w==["host"] and again==out and before==durable_snapshot(snapshot(d.root),fmt),"successful control cold rerun")
        ro_result(e,"verified_accepted")
    # Pair semantic result and working transport on immutable identical inputs.
    return dict(bad_input_stopped_before_admission=True,same_valid_input_sorted_accepted=True,
                receipt_sha256=sha(out),provider_execs=[1,0,0])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for r in ("host","fixture","worker"):
        p.add_argument("--"+r,required=True,type=Path)
        p.add_argument("--"+r+"-sha",required=True)
    p.add_argument("--backend",action="append",choices=("sqlite","jsonl"))
    a=p.parse_args()
    roles=("host","fixture","worker")
    def sealed(r):
        v=getattr(a,r).resolve(strict=True)
        need(v.is_file() and filehash(v)==getattr(a,r+"_sha"),"wrong exact binary")
        return v
    h,f,w=map(sealed,roles)
    need(len({h,f,w})==3 and len({a.host_sha,a.fixture_sha,a.worker_sha})==3,"variant confusion")
    cases={}
    with tempfile.TemporaryDirectory(prefix="proteus-domain-test-") as temp:
        base=Path(temp)
        for b in a.backend or ("sqlite","jsonl"):
            ns=private(base/b)
            fmt=b+"-execution-log"
            cases[b]={"control":controls(f,w,fmt,ns),"refusal":refusal(h,f,w,fmt,private(ns/"refusal"))}
    for r in roles: sealed(r)
    print(json.dumps(dict(cases=cases,host=a.host_sha,fixture=a.fixture_sha,worker=a.worker_sha),sort_keys=True))
if __name__=="__main__":
    main()
