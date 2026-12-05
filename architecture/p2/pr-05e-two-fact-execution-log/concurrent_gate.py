#!/usr/bin/env python3
"""Optional independent gate for two real contenders. Does not replace process_gate.py."""
import argparse, json, os, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path
from process_gate import Driver, Inotify, TYPED, bridge, calls, filehash, need, only_host, physical, private, readonly, ro_result, snapshot

def hold_bridge(args,ready,release,discard,done):
    ready,release,discard,done=map(Path,(ready,release,discard,done))
    class Out:
        def __init__(self):self.buffer=self;self.done=False;self.raw=sys.stdout.buffer
        def write(self,data):
            if not self.done:
                # bridge() already checked physical H1 for modern mode and marked "admitted".
                self.done=True;ready.write_text("init ACK not forwarded\n")
                deadline=time.monotonic()+6
                while not release.exists():
                    if discard.exists():raise SystemExit(0)
                    need(time.monotonic()<deadline,"owner ACK hold timeout");time.sleep(.004)
            return self.raw.write(data)
        def flush(self):self.raw.flush()
    old=sys.stdout;sys.stdout=Out()
    try:bridge(*args)
    finally:
        sys.stdout=old;done.write_text("worker reaped\n")

def pair(host,worker,tmp,fmt,kill_owner):
    a=private(tmp/"owner");b=private(tmp/"contender")
    watches=[private(i/"executable") for i in (a,b)]
    for w in watches:
        shutil.copy2(host,w/"host");(w/"host").chmod(0o700);need(filehash(w/"host")==filehash(host),"private image differs")
    owner=Driver(watches[0]/"host",worker,watches[0],a)
    other=Driver(watches[1]/"host",worker,watches[1],b)
    other.root=owner.root
    trace=a/"trace-owner";shim=a/"store-owner";ready=a/"ready";release=a/"release";discard=a/"discard";done=a/"done"
    args=tuple(map(str,(worker,trace,owner.root,watches[0],fmt)))+(None,)
    shim.write_text("#!"+str(Path(sys.executable).resolve())+"\nimport sys\nsys.dont_write_bytecode=True\nsys.path.insert(0,"+repr(str(Path(__file__).resolve().parent))+")\nfrom concurrent_gate import hold_bridge\nhold_bridge("+repr(args)+","+repr(str(ready))+","+repr(str(release))+","+repr(str(discard))+","+repr(str(done))+")\n");shim.chmod(0o700)
    cmd=[str(owner.host),"--root",str(owner.root),"--store-worker",str(shim),"--store-format",fmt,"run","--source","dual-fixture","--event","same","--implementation","fold","--values=5,-4,10,0"]
    env={k:str(owner.home) for k in ("HOME","TMPDIR","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","XDG_DATA_HOME")}
    mon=Inotify(watches[0]);p=None
    try:
        p=subprocess.Popen(cmd,cwd=owner.home,env=dict(env,LANG="C",PATH=os.defpath),start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        deadline=time.monotonic()+5
        while not ready.exists():
            need(p.poll() is None and time.monotonic()<deadline,"owner did not reach genuine ACK hold");time.sleep(.002)
        need(mon.drain()==["host","admitted"],"owner already dispatched while holding ACK")
        before=snapshot(owner.root);rows_before=physical(owner.root,fmt)
        def durable(snap):
            # A read-only SQLite connection can materialize SHM and an empty WAL;
            # neither commits records. Non-empty WAL, primary and other paths are strict.
            return [(k,v) for k,v in snap if not (k.endswith("records.sqlite-shm") or (k.endswith("records.sqlite-wal") and v=="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"))]
        _,events,w=other.cli(fmt,fail=True);only_host(w);readonly(events)
        need(all(r.get("state")!="verified_accepted" for r in events),"contender reported completion")
        after=snapshot(owner.root); oo=mon.drain()
        need(durable(after)==durable(before) and physical(owner.root,fmt)==rows_before and not oo,"contender changed state or owner dispatched before release: "+str((fmt,sorted({x[0] for x in set(after)^set(before)}),oo)))
        if kill_owner:
            os.killpg(p.pid,signal.SIGKILL)
            discard.write_text("do not forward ACK\n")
        else:release.write_text("forward genuine ACK\n")
        out,err=p.communicate(timeout=8)
        owner_events=[json.loads(x) for x in trace.read_text().splitlines()]
        need(not any(r["t"]=="gate_failure" for r in owner_events),"owner oracle error")
        if kill_owner:
            need(p.returncode==-signal.SIGKILL and not out and not mon.drain(),"killed owner dispatched")
            need(calls(owner_events)==[("create_new","initialize")],"killed owner attempted result")
            # The private worker has a separate process group. Close the held
            # transport and wait until the test-owned wrapper has reaped it.
            deadline=time.monotonic()+4
            while not done.exists():
                need(time.monotonic()<deadline,"worker not reaped after killed owner");time.sleep(.004)
            # Crash may leave transient SHM/WAL; on first reopen SQLite performs normal recovery.
            _,ev,w=other.cli(fmt,verb="show",fail=True);only_host(w);ro_result(ev,"unconfirmed")
            snapshot_after_reopen=snapshot(owner.root)
            _,ev,w=other.cli(fmt,verb="run",fail=True);only_host(w);ro_result(ev,"unconfirmed")
            need(durable(snapshot(owner.root))==durable(snapshot_after_reopen) and physical(owner.root,fmt)==rows_before,"H1 was overwritten on duplicate")
        else:
            need(p.returncode==0 and out and not err and mon.drain()==["host","terminal"],"owner did not uniquely dispatch")
            data=json.loads(out);need(data["receipt"]["accepted"]==TYPED and data["receipt"]["sequence"]==(2 if fmt.endswith("-execution-log") else 1),"incorrect owner result")
            newer,e,w=other.cli(fmt,verb="show");only_host(w);ro_result(e,"verified_accepted");need(newer==out,"wrong result on cold reopen")
        return sorted({Path(x[0]).name for x in set(after)^set(before)})
    finally:
        if p is not None and p.poll() is None:
            os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=4)
        mon.close()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for s in ("host","host-sha","store","store-sha"):ap.add_argument("--"+s,required=True)
    ap.add_argument("--legacy-control",action="store_true");o=ap.parse_args()
    h=Path(o.host).resolve(strict=True);w=Path(o.store).resolve(strict=True)
    need(filehash(h)==o.host_sha and filehash(w)==o.store_sha,"not sealed pair")
    ran={}
    with tempfile.TemporaryDirectory(prefix="proteus-exlog-interleave-") as d:
        for name in ("sqlite","jsonl"):
            fmt=name if o.legacy_control else name+"-execution-log"
            for kill in ([False] if o.legacy_control else [False,True]):
                key=f"{fmt}-"+("kill" if kill else "release")
                ran[key]={"transient_sidecar_changes":pair(h,w,private(Path(d)/key),fmt,kill)}
    need(filehash(h)==o.host_sha and filehash(w)==o.store_sha,"inputs changed")
    print(json.dumps(dict(scope="legacy-only interleave control" if o.legacy_control else "native ExecutionLog/v1 contention",cases=ran,host=o.host_sha,worker=o.store_sha),sort_keys=True))
if __name__=="__main__":main()
