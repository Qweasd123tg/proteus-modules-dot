#!/usr/bin/env python3
"""Linux native test for host-only SIGINT while genuine durable H1 ACK is paused."""
import argparse, json, os, signal, subprocess, sys, tempfile, time
from pathlib import Path
import admission_gate as gate
from process_gate import TYPED, calls, filehash, need, physical, private, sha

def tree(pid, witness):
    shim,storage=map(int,witness.read_text().split())
    ret=[]
    for p,parent in ((pid,None),(shim,pid),(storage,shim)):
        proc=Path(f"/proc/{p}")
        if parent is not None:
            actual_parent=int((proc/"stat").read_text().rsplit(")",1)[1].split()[1])
            need(actual_parent==parent,"unexpected process parent")
        st=(proc/"exe").stat()
        ret.append({"pid":p,"ppid":parent,"exe":Path(os.readlink(proc/"exe")).name,"image":(st.st_dev,st.st_ino)})
    return ret

def test_signal(lab):
    tmp=private(lab.p/"signal")
    trace,shim,ready,release=(tmp/k for k in ("trace","bridge","hold","release"))
    args=tuple(map(str,(lab.worker,trace,lab.state,lab.watch,lab.fmt)))+(None,)
    shim.write_text("#!"+str(Path(sys.executable).resolve())+"\nimport sys\nsys.dont_write_bytecode=True\nsys.path.insert(0,"+
                    repr(str(Path(gate.__file__).resolve().parent))+")\nfrom pathlib import Path\nimport os, subprocess\nfrom admission_gate import holding_bridge\n"+
                    "_popen=subprocess.Popen\ndef _record(*args,**kwargs):\n p=_popen(*args,**kwargs)\n Path("+repr(str(tmp/"ids"))+").write_text(f'{os.getpid()} {p.pid}')\n return p\nsubprocess.Popen=_record\n"+
                    "holding_bridge(*"+repr((args,str(ready),str(release)))+")\n")
    shim.chmod(0o700)
    env={k:str(lab.home) for k in ("HOME","TMPDIR","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","XDG_DATA_HOME")}
    cmd=[str(lab.host),"--root",str(lab.state),"--store-worker",str(shim),"--store-format",lab.fmt,"run","--source","dual-fixture","--event","same","--implementation","fold","--values=5,-4,10,0","--emit-admission"]
    stdout=lab.watch/"stdout"
    mon=gate.KernelWitness(lab.watch)
    p=None
    times={}
    t=time.monotonic_ns()
    try:
        with stdout.open("wb") as fd:
            p=subprocess.Popen(cmd,env=dict(env,LANG="C",PATH=os.defpath),cwd=lab.home,start_new_session=True,stdin=subprocess.DEVNULL,stdout=fd,stderr=subprocess.PIPE)
        while not ready.exists():
            need(p.poll() is None and time.monotonic_ns()-t<3_000_000_000,"actual H1 reply never held")
            time.sleep(.002)
        times["held"]=time.monotonic_ns()
        before=mon.drain()
        need(before==["host","admitted"] and not stdout.stat().st_size,"early provider or notice: "+str(before))
        h1=gate.verify_h1(lab)
        observed=tree(p.pid,tmp/"ids")
        host_file,worker_file=lab.host.stat(),lab.worker.stat()
        need(len(observed)==3 and observed[0]["image"]==(host_file.st_dev,host_file.st_ino) and
             observed[1]["ppid"]==p.pid and observed[1]["image"]==(os.stat(sys.executable).st_dev,os.stat(sys.executable).st_ino) and
             observed[2]["ppid"]==observed[1]["pid"] and observed[2]["image"]==(worker_file.st_dev,worker_file.st_ino),"host→bridge→pristine worker not observed: "+str(observed))
        target=os.pidfd_open(p.pid)
        try:
            times["sent"]=time.monotonic_ns()
            signal.pidfd_send_signal(target,signal.SIGINT)
        finally:
            os.close(target)
        # Give the separately scheduled signal watcher a chance to run before ACK;
        # this is controlled fixture hold time, not a latency benchmark.
        time.sleep(.040)
        need(p.poll() is None and not mon.drain() and stdout.stat().st_size==0,"command escaped held ACK after SIGINT")
        release.touch(exist_ok=False)
        times["released"]=time.monotonic_ns()
        _,err=p.communicate(timeout=8)
        times["exited"]=time.monotonic_ns()
        need(p.returncode>0 and b"event reserved; canceled before dispatch; no retry" in err,"wrong exit or cancel phase: "+repr((p.returncode,err[-512:])))
        after=mon.drain()
        need(after==[] and stdout.read_bytes()==b"","post-cancel provider/mutation/output: "+str(after))
        records=[json.loads(x) for x in trace.read_text().splitlines()]
        need(not any(x["t"]=="gate_failure" for x in records) and any(x["t"]=="physical_H1" for x in records) and calls(records)==[("create_new","initialize")],"physical acceptance call sequence changed: "+str(records))
        need(gate.verify_h1(lab)==h1,"H1 changed at shutdown")
        gate.verifiable_no_retry(lab)
        need(not list(lab.home.iterdir()),"unexpected user-state write")
        return {"exit":p.returncode,"diagnostic":err.decode().strip(),"processes":[{k:v for k,v in proc.items() if k!="image"} for proc in observed],"target":p.pid,"dispatch_count":0,"events":before+after,"durable_rows":[1],"cold_show_duplicate_no_compute":True,"h1_row_digest":sha(json.dumps(h1,sort_keys=True,separators=(",",":")).encode()),"milliseconds":{"start_to_held":round((times["held"]-t)/1e6,3),"signal_to_ack_release":round((times["released"]-times["sent"])/1e6,3),"ack_release_to_observed_exit":round((times["exited"]-times["released"])/1e6,3)}}
    finally:
        mon.close()
        if p is not None and p.poll() is None:
            os.killpg(p.pid,signal.SIGKILL)
            p.communicate(timeout=4)

def control(lab):
    out,_,_,w=lab.run(emit=True,hold=True)
    line,terminal=gate.complete_lines(out,2)
    gate.verify_notice(line,physical(lab.state,lab.fmt)[0][2])
    end=json.loads(terminal)
    need(w==["host","admitted","notice_write","host","terminal","notice_write"] and end["receipt"]["sequence"]==2 and end["receipt"]["accepted"]==TYPED,"positive non-signaled calibration failed")
    return {"events":w,"dispatch_count":1,"terminal":TYPED}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("host","store"): p.add_argument("--"+arg,required=True,type=Path)
    for arg in ("host-sha","store-sha"): p.add_argument("--"+arg,required=True)
    p.add_argument("--rounds",type=int,default=3,choices=range(1,6))
    a=p.parse_args()
    h,s=a.host.resolve(),a.store.resolve()
    def seals():
        need((filehash(h),filehash(s))==(a.host_sha,a.store_sha),"binary seal mismatch")
    seals()
    r={"format":1,"host_sha":a.host_sha,"worker_sha":a.store_sha,"kernel":os.uname().release,"rounds_per_format":a.rounds,"signaled":{},"no_signal_controls":{}}
    for fmt in ("sqlite-execution-log","jsonl-execution-log"):
        r["signaled"][fmt]=[]
        for func in [control]+[test_signal]*a.rounds:
            with tempfile.TemporaryDirectory(prefix="proteus-sigint-case-") as path:
                lab=gate.Lab(Path(path),h,s,fmt)
                item=func(lab)
                if func is control:r["no_signal_controls"][fmt]=item
                else:r["signaled"][fmt].append(item)
    seals()
    print(json.dumps(r,indent=2,sort_keys=True))
if __name__=="__main__": main()
