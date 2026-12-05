#!/usr/bin/env python3
"""Use only matching private test executables and new, empty synthetic roots."""
import argparse
import json
import os
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import cancel_check as cc
import process_gate as pg
from process_gate import (Driver, Inotify, calls, durable_snapshot, filehash,
                          need, private, sha, snapshot)


def shim(path, worker, trace, root, watch, fmt):
    args=tuple(map(str,(worker, trace, root, watch, fmt))) + (None,)
    path.write_text("#!"+str(Path(sys.executable).resolve())+
                    "\nimport sys\nsys.dont_write_bytecode=True\nsys.path.insert(0,"+
                    repr(str(Path(__file__).resolve().parent))+
                    ")\nfrom process_gate import bridge\nbridge(*"+repr(args)+")\n")
    path.chmod(0o700)


def observe(marker, proc):
    until=time.monotonic()+2.5
    while not marker.exists():
        need(proc.poll() is None and time.monotonic()<until,"no typed dispatch before timeout")
        time.sleep(.002)
    return json.loads(marker.read_bytes())


def dead(fd):
    with selectors.DefaultSelector() as sel:
        sel.register(fd,selectors.EVENT_READ)
        return bool(sel.select(2))


def scenario(host, held, worker, backend, fault):
    fmt=backend+"-execution-log"
    with tempfile.TemporaryDirectory(prefix="proteus-05h-private-") as temp:
        d=Path(temp); watch=private(d/"watch"); root=private(d/"state"); home=private(d/"home")
        exe=watch/"host"
        shutil.copy2(held,exe); exe.chmod(0o700)
        need(filehash(exe)==filehash(held),"fixture executable seal mismatch")
        pending=watch/"provider-entered"
        bridge=d/"store-bridge"; trace=d/"trace.jsonl"; shim(bridge,worker,trace,root,watch,fmt)
        cmd=[str(exe),"--root",str(root),"--store-worker",str(bridge),"--store-format",fmt,
             "run","--source","dual-fixture","--event","same","--implementation","fold","--values=5,-4,10,0"]
        env={k:str(home) for k in ("HOME","TMPDIR","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","XDG_DATA_HOME")}
        mon=Inotify(watch); waiter=None; owner=None; process=None
        try:
            process=subprocess.Popen(cmd,cwd=home,env=dict(env,LANG="C",PATH=os.defpath),
                start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            owner=os.pidfd_open(process.pid)
            entry=observe(pending,process); start=time.monotonic()
            anchor=cc.capture(pg,root,fmt)
            w=cc.live_provider(pending,anchor,exe,process.pid)
            pid=w["pid"]
            need(pid==entry["pid"],"provider marker changed")
            waiter=os.pidfd_open(pid)
            fixed=durable_snapshot(snapshot(root),fmt)
            if fault=="sigint":
                signal.pidfd_send_signal(owner,signal.SIGINT)
            out,err=process.communicate(timeout=8)
            elapsed=time.monotonic()-start
            marker_opens=mon.drain()
            expected=b" canceled" if fault=="sigint" else b" timed out"
            need(process.returncode==1 and not out and expected in err and
                 b"compute outcome unconfirmed; no retry" in err,
                 "wrong terminal stop diagnostic "+sha(err))
            if fault=="deadline":
                need(1.5<=elapsed<=6,"deadline not observed within broad fixture bounds")
            need(dead(waiter),"supervised child did not exit after host terminal stop")
            dispatched=cc.verify_attempt_count(marker_opens)
        finally:
            if process is not None and process.poll() is None:
                os.killpg(process.pid,signal.SIGKILL)
                process.communicate(timeout=3)
            if waiter is not None:
                try:
                    signal.pidfd_send_signal(waiter,signal.SIGKILL)
                except ProcessLookupError:
                    pass
            for fd in (waiter,owner):
                if fd is not None: os.close(fd)
            mon.close()
        events=list(map(json.loads,trace.read_text().splitlines()))
        need(calls(events)==[("create_new","initialize")] and
             sum(e["t"]=="physical_H1" for e in events)==1 and
             not any(e["t"]=="gate_failure" for e in events),
             "original stopped run attempted completion append")
        cc.check_h1(pg,root,anchor)
        need(durable_snapshot(snapshot(root),fmt)==fixed and not list(home.iterdir()),
             "stop changed H1 or wrote outside synthetic state")
        clean=watch/"clean";shutil.copy2(host,clean);clean.chmod(0o700)
        need(filehash(clean)==filehash(host),"pristine host copy mismatch")
        cold=Driver(exe,worker,watch,private(d/"control"))
        # Cold observations must use the original non-holding host; put it at the
        # watched basename before starting the new processes.
        clean.replace(exe);cold.root=root
        closed=cc.verify_cold(pg,cold,anchor)
        return dict(recovery_state="H1/unconfirmed",start_dispatch_show_duplicate=[dispatched]+[x["provider_execs"] for x in closed["cold_reads"]],
                    physical_h1_sha256=anchor["row_sha256"],fault=fault,
                    typed_provider_before_fault=True,provider_exited=True,
                    observed_ms_after_provider_entry=round(elapsed*1000),stderr_sha256=sha(err))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for role in ("host","held","worker"):
        ap.add_argument("--"+role,required=True,type=Path);ap.add_argument("--"+role+"-sha",required=True)
    ap.add_argument("--backend",choices=("sqlite","jsonl"),action="append")
    ap.add_argument("--fault",choices=("sigint","deadline"),action="append")
    a=ap.parse_args()
    def get(role):
        p=getattr(a,role).resolve(strict=True)
        need(p.is_file() and filehash(p)==getattr(a,role+"_sha"),"binary seal mismatch")
        return p
    h,f,w=map(get,("host","held","worker"))
    need(len({h,f,w})==3 and len({a.host_sha,a.held_sha,a.worker_sha})==3,"variant confusion")
    result={b:{k:scenario(h,f,w,b,k) for k in (a.fault or ("sigint","deadline"))} for b in (a.backend or ("sqlite","jsonl"))}
    for role in ("host","held","worker"):get(role)
    print(json.dumps(dict(cases=result,host=a.host_sha,held=a.held_sha,worker=a.worker_sha),sort_keys=True))
if __name__=="__main__":
    main()
