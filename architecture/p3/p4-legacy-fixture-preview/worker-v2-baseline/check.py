"""Read-only session_storage/v2 probe on verified copies of two historical synthetic cases."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import select
import signal
import subprocess
import time

BIN = "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686"
ORACLE = "04ddd68dbf9f8c43649749bc32526339e92dd9ba553418979e6e7c9fc97f198f"
LIMIT = 4*1024*1024

def require(ok, label):
    if not ok:
        raise RuntimeError(label)

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def json_bytes(x):
    return json.dumps(x, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode()

def restrict():
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMIT,LIMIT))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))

class Worker:
    def __init__(self, exe, backend, cwd):
        self.b=backend
        self.n=0
        self.buf=bytearray()
        self.err=(cwd/f"{backend}.stderr").open("xb")
        self.end=time.monotonic()+12
        env={"LANG":"C","LC_ALL":"C","PATH":"/usr/bin:/bin","TZ":"UTC","HOME":str(cwd),"TMPDIR":str(cwd)}
        self.p=subprocess.Popen([exe],cwd=cwd,env=env,stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE,stderr=self.err,preexec_fn=restrict,start_new_session=True)
    def close(self):
        self.p.stdin.close()
        try:
            if self.p.wait(timeout=2)!=0:
                raise RuntimeError("worker exited with nonzero status")
        except subprocess.TimeoutExpired:
            os.killpg(self.p.pid, signal.SIGTERM)
            try:
                self.p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(self.p.pid, signal.SIGKILL)
                self.p.wait(timeout=2)
            raise RuntimeError("worker did not stop after closing stdin")
        finally:
            self.p.stdout.close()
            self.err.close()
    def ask(self,method,params):
        id=f"h:1:{self.n}"
        self.n+=1
        frame=json_bytes(dict(jsonrpc="2.0",id=id,method=method,params=params))
        require(len(frame)<=65536,"unexpected input frame")
        self.p.stdin.write(frame+b"\n")
        self.p.stdin.flush()
        fd=self.p.stdout.fileno()
        while True:
            end=self.buf.find(10)
            if end>=0:
                raw=bytes(self.buf[:end])
                del self.buf[:end+1]
                obj=json.loads(raw)
                require(obj.get("id")==id and obj.get("jsonrpc")=="2.0","unexpected response identity")
                require("result" in obj,f"{method} returned a storage error: {obj.get('error',{}).get('code')}")
                return obj["result"]
            t=self.end-time.monotonic()
            require(t>0 and select.select([fd],[],[],t)[0],"deadline")
            x=os.read(fd,32768)
            require(x and len(self.buf)+len(x)<=LIMIT,"EOF or >4 MiB response")
            self.buf.extend(x)
    def init(self):
        r=self.ask("initialize",dict(protocol_version="v3",component_id="legacy-read-fixture",
             exports=[dict(slot="session_storage",module_id=self.b,contract_version="v2",
             composition="select_one",module_config={},host_features=[])]))
        require(r["exports"][0]["contract_version"]=="v2","worker contract")
    def read(self,op,**args):
        require(op in {"open","open_snapshot","read_records","read_conversation","release_snapshot"},"read-only probe")
        return self.ask("execute",dict(export={"slot":"session_storage","module_id":self.b},
            lineage={"root_invocation_id":f"h:1:{self.n}","parent_invocation_id":None,"depth":0},
            params=dict(operation=op,**args)))

def scenario(g, src, case, out, exe, b):
    old,oldrows,_=g["historical"](src,b)
    rel,ws,sid=g["shape"](src,b)
    clone=(case/f"http-{b}"/rel).resolve(strict=True)
    source=g["paths"](old,b)
    copies=g["paths"](clone,b)
    require(clone.is_relative_to(case) and not clone.is_relative_to(src),"target not disposable")
    pinned=[sha(p) for p in source]
    require([sha(p) for p in copies]==pinned and all(not os.path.samefile(x,y) for x,y in zip(source,copies,strict=True)),
            "not exact independent clone")
    expected=[row if b=="sqlite" else {**{k:v for k,v in row.items() if k not in {"kind","payload"}},
              "entry":{"kind":kind,"payload":payload}} for _,kind,payload,row in oldrows]
    deliveries=[]
    snap0=None
    for n in (0,1):
        cwd=out/f"{b}-{n}"
        cwd.mkdir(mode=0o700)
        with closing(Worker(exe,b,cwd)) as w:
            w.init()
            d=w.read("open",path=str(clone))["descriptor"]
            require(d["session"]["session_id"]==sid and Path(d["local_path"])==clone and Path(d["workspace_path"])==ws,
                    "wrong reopened session identity")
            sn=w.read("open_snapshot",session=d["session"])["snapshot"]
            require(sn["revision"]==dict(session_seq=16,history_revision=4),"wrong revision")
            if snap0 is None:snap0=sn["content_sha256"]
            require(sn["content_sha256"]==snap0,"reopen digest changed")
            data=[]
            after=0
            while True:
                p=w.read("read_records",snapshot=sn,after_seq=after,limit=3)["page"]
                require(p["snapshot"]==sn and 0<len(p["records"])<=3,"page bounds or handle")
                data.extend(p["records"])
                if p["next_after_seq"] is None:
                    break
                require(p["next_after_seq"]>after and len(data)<16,"page progression")
                after=p["next_after_seq"]
            require(data==expected,"canonical records differ from archived source")
            conv=w.read("read_conversation",snapshot=sn,point={"kind":"current"})["conversation"]
            final=next(x[2] for x in reversed(oldrows) if x[1]=="history_mutated")
            require(conv["messages"]==final["messages"] and conv["revision"]==sn["revision"],"wrong history projection")
            w.read("release_snapshot",snapshot=sn)
            deliveries.append({"canonical_records":len(data),"messages":len(conv["messages"]),
                  "revision":sn["revision"],"snapshot_content_sha256":sn["content_sha256"]})
        require([sha(p) for p in copies]==pinned and [sha(p) for p in source]==pinned,"canonical input mutated")
    return dict(backend=b,normal_read_only_workers=2,raw_canonical_source_and_copy_unchanged=True,checks=deliveries)

def main():
    p=argparse.ArgumentParser()
    for n in ("archive","case","oracle","worker","out"):p.add_argument("--"+n,required=True,type=Path)
    a=p.parse_args()
    src,case,oracle,exe,out=(x.resolve() for x in (a.archive,a.case,a.oracle,a.worker,a.out))
    require(not out.exists() and out.parent==case.parent and not case.is_relative_to(src) and not src.is_relative_to(case),"isolated output required")
    require(sha(exe)==BIN and sha(oracle)==ORACLE,"invalid executable or oracle")
    require(os.statvfs(case).f_bavail*os.statvfs(case).f_frsize > 2**31+32*1024*1024,"workspace floor")
    require(os.statvfs("/tmp").f_bavail*os.statvfs("/tmp").f_frsize >= 536*1024*1024,"/tmp floor")
    out.mkdir(mode=0o700)
    g=runpy.run_path(str(oracle))
    result=[scenario(g,src,case,out,exe,b) for b in ("jsonl","sqlite")]
    print(json.dumps(dict(scope="historical Modules session_storage/v2 only, not post-migration Core or HTTP",
             worker_sha256=BIN,oracle_sha256=ORACLE,child_file_limit=LIMIT,checks=result),indent=2))
if __name__=="__main__":
    main()
