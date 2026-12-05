#!/usr/bin/env python3
"""Native process gate: only sealed, private aggregate lab binaries and disposable event state."""
import argparse, ctypes, hashlib, json, os, shutil, signal, sqlite3, struct, subprocess, sys, tempfile, uuid
from contextlib import closing
from pathlib import Path

def need(ok,s):
    if not ok: raise ValueError(s)
def sha(x): return hashlib.sha256(x).hexdigest()
def filehash(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def private(p): p.mkdir(mode=0o700); return p
def fmt_tag(fmt):return fmt+"/v1" if "-" in fmt else fmt+"-aggregate/v1"
def backend(fmt):return fmt.split("-")[0]
def snapshot(root):
    return sorted((str(p.relative_to(root)),filehash(p) if p.is_file() else None) for p in root.rglob("*"))

def durable_snapshot(snap,fmt):
    if backend(fmt)!="sqlite": return snap
    empty=sha(b"")
    return [(k,v) for k,v in snap if not (k.endswith("records.sqlite-shm") or
                 (k.endswith("records.sqlite-wal") and v==empty))]

class Inotify:
    # Watch only our new private executable inode's own directory. A distinct file open
    # before forwarding each handshake breaks the kernel's adjacent-event coalescing.
    def __init__(self, path):
        libc=ctypes.CDLL(None,use_errno=True)
        self.fd=libc.inotify_init1(os.O_CLOEXEC|os.O_NONBLOCK)
        need(self.fd>=0,"native Linux inotify unavailable")
        need(libc.inotify_add_watch(self.fd,os.fsencode(path),0x20)>=0,"private watch unavailable")
    def drain(self):
        out=[]
        while True:
            try: raw=os.read(self.fd,65536)
            except BlockingIOError:return out
            i=0
            while i<len(raw):
                wd,mask,cookie,n=struct.unpack_from("iIII",raw,i);i+=16
                need(not mask&0x4000 and wd>=0,"lost inotify evidence")
                out.append(raw[i:i+n].split(b"\0")[0].decode());i+=n
    def close(self):os.close(self.fd)

def physical(root, fmt):
    b=backend(fmt); hits=list(root.rglob("records."+b))
    need(len(hits)==1,"expected exactly one private primary")
    p=hits[0]
    if b=="jsonl":
        lines=p.read_bytes().splitlines(keepends=True)
        need(bool(lines) and all(x.endswith(b"\n") for x in lines),"partial JSONL frame")
        seal=json.loads(lines[0])
        need(seal["format"]==fmt_tag(fmt),"physical JSONL format")
        need(int(seal["head"],16)==len(lines)-1 and int(seal["end"],16)==sum(map(len,lines)),"physical JSONL seal/head")
        need(sha(b"".join(lines[1:]))==seal["prefix"],"JSONL prefix digest")
        return [(v["seq"],v["id"],v["record"]) for v in map(json.loads,lines[1:])]
    # The writer is paused after commit. Query a disposable copy INCLUDING WAL;
    # never open the actual fixture for inspection (SQLite may create SHM on read).
    with tempfile.TemporaryDirectory(prefix="exlog-oracle-") as td:
        q=Path(td)/p.name;shutil.copyfile(p,q)
        wal=p.with_name(p.name+"-wal")
        if wal.exists():shutil.copyfile(wal,Path(str(q)+"-wal"))
        with closing(sqlite3.connect(str(q))) as db:
            meta=db.execute("SELECT format,head FROM record_store_identity").fetchall()
            rows=db.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()
        need(meta==[(fmt_tag(fmt),len(rows))],"physical SQLite identity/head")
        return [(s,k,json.loads(v)) for s,k,v in rows]

def checkrow(row,binding,sequence):
    kind={1:"admission",2:"completion"}[sequence]
    need(isinstance(row,dict) and row.get("schema")=="ExecutionLog/v1" and row.get("sequence")==sequence,"wrong envelope")
    need(all(row[k]==binding[k] for k in ("generation","log_id","execution_id")),"wrong row binding")
    need(all(row[k]==binding[kind][k] for k in ("operation_id","record_id")),"wrong row identity")
    ids=[binding[slot][field] for slot in ("admission","completion") for field in ("record_id","operation_id")]
    need(len(set(ids))==4 and all(uuid.UUID(i).int for i in ids),"missing/distinct row identities")
    f=row["fact"];need(f["type"]=={1:"admitted",2:"result_accepted"}[sequence],"wrong fact")
    if sequence==1:
        need(f["completion"]==binding["completion"] and f["count"]==4 and f["input_sha256"]==INPUT and f["implementation"] in ("fold","sorted"),"row1 lost input/implementation")
    else:need(f["admission_record"]==binding["admission"]["record_id"] and f["candidate"]==TYPED,"row2 lost admission/input/result")

INPUT=sha(b'{"values":[5,-4,10,0]}')
TYPED=dict(schema_version=1,contract="aggregate/v1",input_sha256=INPUT,result=dict(count=4,min=-4,max=10,sum=11))

def bridge(worker,trace,root,watch,expected,drop):
    worker,trace,root,watch=map(Path,(worker,trace,root,watch))
    def note(**v):
        with trace.open("a") as f: f.write(json.dumps(v,sort_keys=True)+"\n")
    def mark(s):
        # Marker opens, not timestamps: same kernel queue as executable-open evidence.
        with (watch/s).open("ab"):pass
    worker_proc=subprocess.Popen([str(worker)],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    wire=None;cfg=None;modern=expected.endswith("-execution-log")
    try:
        for line in sys.stdin.buffer:
            req=json.loads(line);m=req.get("method")
            need(m in ("initialize","append_accepted","accepted"),"unexpected storage call")
            if m=="initialize":
                cfg=req["params"]["exports"][0]["module_config"];wire=cfg["format"]
                need(wire==fmt_tag(expected),"wrong format sent")
                if modern:
                    if cfg["mode"]=="create_new":checkrow(cfg["admission"],cfg["binding"],1)
                    else:need(cfg.get("admission") is None,"read gave admission authority")
                    if drop in ("wrong_completion_record_id","wrong_completion_operation_id"):
                        # Existing host launches real private worker in its own unchanged environment;
                        # change one UUID in that specific initialize request only.
                        need(cfg["mode"]=="open_existing","witness can only perturb private H1 read")
                        key=drop.removeprefix("wrong_completion_")
                        old=cfg["binding"]["completion"][key]
                        other=str(uuid.uuid5(uuid.UUID(old),"proteus synthetic completion binding gate"))
                        need(old!=other,"foreign identity must differ")
                        cfg["binding"]["completion"][key]=other
                        line=canonical(req)+b"\n";note(t="foreign_H1_completion",changed=key)
            if modern and m=="append_accepted":
                pp=req["params"]["params"];need(pp["expected_sequence"]==1,"bad append expected head");checkrow(pp["row"],cfg["binding"],2)
            mode=cfg["mode"];note(t="call",m=m,mode=mode,fmt=wire)
            if drop=="precommit_partial_request" and m=="append_accepted":
                need(modern and mode=="create_new","precommit injection must target original writer only")
                a=cfg["admission"]
                need(physical(root,expected)==[(1,a["operation_id"],a)],"precommit observer did not see only physical H1")
                before=sha(canonical(durable_snapshot(snapshot(root),expected)))
                mark("precommit")
                # A complete JSON object without LF can still dispatch at EOF
                # in the SDK. Remove a byte essential to parsing too.
                complete=line.rstrip()
                need(complete.endswith(b"}"),"unexpected request frame")
                partial=complete[:-1]
                try:json.loads(partial)
                except json.JSONDecodeError:pass
                else:raise ValueError("request could still dispatch at EOF")
                worker_proc.stdin.write(partial);worker_proc.stdin.close()
                need(worker_proc.stdout.read(1)==b"","worker emitted unexpected reply to truncated request")
                worker_exit=worker_proc.wait(timeout=3)
                need(worker_exit>0,"worker did not explicitly reject the truncated frame")
                note(t="precommit_request_truncated",state_sha256=before,n_bytes=len(partial),worker_exit=worker_exit)
                break
            worker_proc.stdin.write(line);worker_proc.stdin.flush();raw=worker_proc.stdout.readline()
            if not raw:note(t="eof",m=m);break
            reply=json.loads(raw);need("method" not in reply and reply["id"]==req["id"],"invalid/callback worker reply")
            r=reply.get("result",{});state=r.get("state","ok") if "error" not in reply else "error"
            note(t="reply",m=m,state=state)
            if m=="initialize" and mode=="create_new" and state=="ok":
                if modern:
                    rows=physical(root,expected);h=cfg["admission"]
                    need(rows==[(1,h["operation_id"],h)],"genuine create ACK precedes expected physical H1")
                    note(t="physical_H1")
                mark("admitted")
                if drop=="init":note(t="dropped_init");break
            if m=="append_accepted" and state=="ok":
                need(r["sequence"]==(2 if modern else 1),"real committed receipt missing")
                if modern:
                    rows=physical(root,expected);a=cfg["admission"];b=req["params"]["params"]["row"]
                    need(rows==[(1,a["operation_id"],a),(2,b["operation_id"],b)],"ACK precedes expected physical H2")
                    note(t="physical_H2")
                mark("terminal")
                if drop=="commit":note(t="dropped_commit",digest=sha(canonical(r)));break
            sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
    except Exception as exc:
        note(t="gate_failure",kind=type(exc).__name__,why=str(exc));raise
    finally:
        worker_proc.stdin.close()
        try:worker_proc.wait(3)
        except subprocess.TimeoutExpired:worker_proc.kill();worker_proc.wait()

class Driver:
    def __init__(self,host,worker,watch,p):
        self.host,self.worker,self.watch=host,worker,watch
        self.root=private(p/"state");self.home=private(p/"home");self.n=0;self.p=p

    def cli(self,fmt, *, verb="run", imp="fold", drop=None, fail=False, invalid=False, different=False):
        self.n+=1; trace=self.p/f"trace-{self.n}";shim=self.p/f"bridge-{self.n}"
        args=tuple(map(str,(self.worker,trace,self.root,self.watch,fmt)))+(drop,)
        shim.write_text("#!"+str(Path(sys.executable).resolve())+"\nimport sys\nsys.dont_write_bytecode=True\nsys.path.insert(0,"+repr(str(Path(__file__).resolve().parent))+")\nfrom process_gate import bridge\nbridge(*"+repr(args)+")\n");shim.chmod(0o700)
        cmd=[str(self.host),"--root",str(self.root),"--store-worker",str(shim),"--store-format",fmt,verb,"--source","dual-fixture","--event","same"]
        if verb=="run":cmd+=["--implementation",imp,"--values="+("1000001" if invalid else "5,-4,10,1" if different else "5,-4,10,0")]
        mon=Inotify(self.watch)
        try:
            env={k:str(self.home) for k in ("HOME","TMPDIR","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","XDG_DATA_HOME")}
            p=subprocess.Popen(cmd,cwd=self.home,env=dict(env,PATH=os.defpath,LANG="C"),start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:out,err=p.communicate(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=4);raise ValueError("fixture timeout")
            opens=mon.drain()
        finally:mon.close()
        events=[json.loads(x) for x in trace.read_text().splitlines()] if trace.exists() else []
        for e in events:need(e["t"]!="gate_failure","bridge rejected: "+str(e))
        need(not list(self.home.iterdir()),"output outside synthetic event store")
        need(p.returncode>0 and not out and err if fail else p.returncode==0 and out and not err,fmt+" "+verb+" unexpected exit, diagnostic sha256="+sha(err))
        return out,events,opens

def calls(e):return [(r["mode"],r["m"]) for r in e if r["t"]=="call"]
def readonly(e):
    need(calls(e) and all(c[0]=="open_existing" and c[1] in ("accepted","initialize") for c in calls(e)),"not a read-only opening")
def only_host(opens):need(opens==["host"],"unexpected compute/open: "+str(opens))
def ro_result(e,state):
    readonly(e)
    need(calls(e)==[("open_existing","initialize"),("open_existing","accepted")] and any(r.get("m")=="accepted" and r.get("state")==state for r in e),"wrong read projection")
def both_fmt(tag):
    b=backend(tag);other="jsonl" if b=="sqlite" else "sqlite"
    return ({b,other,b+"-execution-log",other+"-execution-log"}-{tag})

def accepted(d,fmt):
    modern=fmt.endswith("-execution-log")
    _,e,opens=d.cli(fmt,invalid=True,fail=True);only_host(opens);need(not e and not list(d.root.iterdir()),"invalid input touched state")
    out,e,opens=d.cli(fmt,drop="commit",imp="fold" if backend(fmt)=="sqlite" else "sorted")
    need(opens==["host","admitted","host","terminal"],"not one host, genuine initialize, one provider self-exec, genuine terminal: "+str(opens))
    need(calls(e)==[("create_new","initialize"),("create_new","append_accepted"),("open_existing","initialize"),("open_existing","accepted")],"expected real write followed by readonly reconcile")
    need(sum(r["t"]=="physical_H1" for r in e)==int(modern) and sum(r["t"]=="physical_H2" for r in e)==int(modern),"physical verification missing")
    ro_result(e[next(i for i,r in enumerate(e) if r["t"]=="dropped_commit")+1:],"verified_accepted")
    app=json.loads(out);rec=app["receipt"];need(rec["accepted"]==TYPED and rec["sequence"]==(2 if modern else 1),"incorrect typed receipt/head")
    need(app["source"]=="dual-fixture" and app["event"]=="same" and app["contract"]=="aggregate/v1","wrong event")
    need([r["digest"] for r in e if r["t"]=="dropped_commit"]==[sha(canonical(rec))],"echo differs from genuine lost result")
    state=snapshot(d.root)
    for verb in ("show","run"):
        out2,e,opens=d.cli(fmt,verb=verb,imp="sorted");only_host(opens);ro_result(e,"verified_accepted")
        need(out2==out and state==snapshot(d.root),verb+" changed receipt or bytes")
    _,e,opens=d.cli(fmt,different=True,fail=True);only_host(opens);ro_result(e,"verified_accepted")
    need(state==snapshot(d.root),"valid conflicting input changed primary")
    return out

def suite(host,worker,control):
    cases={}
    with tempfile.TemporaryDirectory(prefix="proteus-exlog-private-process-") as s:
        base=Path(s);watch=private(base/"private-exec");exe=watch/"host";shutil.copy2(host,exe);exe.chmod(0o700)
        need(filehash(host)==filehash(exe),"executable copy mismatch")
        for fmt in (["sqlite","jsonl"] if control else ["sqlite","jsonl","sqlite-execution-log","jsonl-execution-log"]):
            d=Driver(exe,worker,watch,private(base/fmt));out=accepted(d,fmt);before=snapshot(d.root)
            for foreign in sorted(both_fmt(fmt)):
                if control and foreign.endswith("-execution-log"):continue
                for v in ("show","run"):
                    _,e,w=d.cli(foreign,verb=v,fail=True);only_host(w);readonly(e)
                    need(not any(r.get("state") in ("verified_absent","verified_accepted","unconfirmed") for r in e),"foreign accepted")
                    need(snapshot(d.root)==before,"foreign invocation changed a byte or path")
            cases[fmt]={"lost_ack_and_cold_show_duplicate":True,"cross_reads":2 if control else 6,"receipt_sha256":sha(out),"observed_compute_self_execs":{"run":1,"show":0,"duplicate":0}}
            if not fmt.endswith("-execution-log"):continue
            h=Driver(exe,worker,watch,private(base/(fmt+"-h1")))
            _,e,w=h.cli(fmt,verb="show",fail=True);only_host(w)
            need(not list(h.root.iterdir()) and all(m=="open_existing" for m,_ in calls(e)),"absent slot opened for write")
            _,e,w=h.cli(fmt,drop="init",fail=True)
            need(w==["host","admitted"] and calls(e)==[("create_new","initialize")] and any(r["t"]=="physical_H1" for r in e) and any(r["t"]=="dropped_init" for r in e),"lost H1 ACK dispatched or absent")
            before=snapshot(h.root); h1=physical(h.root,fmt)
            need(len(h1)==1 and h1[0][0]==1,"lost init did not leave exactly H1")
            for verb in ("show","run"):
                _,e,w=h.cli(fmt,verb=verb,fail=True);only_host(w);ro_result(e,"unconfirmed");need(durable_snapshot(snapshot(h.root),fmt)==durable_snapshot(before,fmt) and physical(h.root,fmt)==h1,"H1 replay changed authoritative state")
            for key in ("record_id","operation_id"):
                _,e,w=h.cli(fmt,verb="show",drop="wrong_completion_"+key,fail=True);only_host(w)
                need(calls(e)==[("open_existing","initialize")],"altered completion binding made it past initialize")
                need([r.get("changed") for r in e if r["t"]=="foreign_H1_completion"]==[key],"altered something other than one completion key")
                need(any(r.get("m")=="initialize" and (r.get("state")=="error" or r["t"]=="eof") for r in e),"missing actual worker rejection")
                need(not any(r.get("state") in ("unconfirmed","verified_absent","verified_accepted") for r in e) and durable_snapshot(snapshot(h.root),fmt)==durable_snapshot(before,fmt) and physical(h.root,fmt)==h1,"wrong completion produced projection or changed authoritative bytes")
            cases[fmt]["foreign_H1_completion_keys_rejected_at_initialize"]=2
            cases[fmt]["lost_admission_ack_then_H1_readonly_no_compute"]=True
            cases[fmt]["transient_h1_sidecars"]=sorted({Path(x[0]).name for x in set(snapshot(h.root)) ^ set(before)})
        need(filehash(host)==filehash(exe),"host changed in fixture")
    return cases

def precommit_suite(host,worker):
    cases={}
    with tempfile.TemporaryDirectory(prefix="proteus-exlog-private-precommit-") as s:
        base=Path(s);watch=private(base/"private-exec");exe=watch/"host"
        shutil.copy2(host,exe);exe.chmod(0o700)
        need(filehash(host)==filehash(exe),"executable copy mismatch")
        for name in ("sqlite","jsonl"):
            fmt=name+"-execution-log";d=Driver(exe,worker,watch,private(base/name))
            _,e,opens=d.cli(fmt,fail=True,drop="precommit_partial_request")
            need(opens==["host","admitted","host","precommit"],"precommit must lose request after exactly one compute")
            need(calls(e)==[("create_new","initialize"),("create_new","append_accepted"),("open_existing","initialize"),("open_existing","accepted")],"transport loss did not reconcile read only")
            fault=[r for r in e if r["t"]=="precommit_request_truncated"]
            need(len(fault)==1 and not any(r["t"]=="physical_H2" for r in e),"unexpected commit/result at truncated transport")
            ro_result(e[e.index(fault[0])+1:],"unconfirmed")
            rows=physical(d.root,fmt)
            need(len(rows)==1 and rows[0][0]==1 and rows[0][2]["fact"]["type"]=="admitted","no exact durable H1")
            before=durable_snapshot(snapshot(d.root),fmt)
            need(sha(canonical(before))==fault[0]["state_sha256"],"transport loss changed durable precommit bytes or structure")
            for verb in ("show","run"):
                _,rr,w=d.cli(fmt,verb=verb,fail=True);only_host(w);ro_result(rr,"unconfirmed")
                need(durable_snapshot(snapshot(d.root),fmt)==before and physical(d.root,fmt)==rows,"cold retry changed H1")
            cases[fmt]={"request_bytes":fault[0]["n_bytes"],"worker_expected_failure_status":fault[0]["worker_exit"],"observed_compute_self_execs":{"original":1,"show":0,"duplicate":0},"durable_head":1}
        need(filehash(host)==filehash(exe),"fixture modified host")
    return cases

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for p in ("host","host-sha","store","store-sha"):ap.add_argument("--"+p,required=True)
    ap.add_argument("--legacy-control",action="store_true",help="observable host/provider sequencing and two old physical formats only; never P2 acceptance")
    ap.add_argument("--precommit-only",action="store_true",required=True)
    a=ap.parse_args();need(not a.legacy_control,"this private gate is modern precommit only")
    h=Path(a.host).resolve(strict=True);w=Path(a.store).resolve(strict=True)
    need(filehash(h)==a.host_sha and filehash(w)==a.store_sha and h!=w,"binary seal mismatch")
    cases=precommit_suite(h,w)
    need(filehash(h)==a.host_sha and filehash(w)==a.store_sha,"input binary changed")
    print(json.dumps(dict(scope="ExecutionLog/v1 sealed paired precommit request truncation",host=a.host_sha,store=a.store_sha,cases=cases),sort_keys=True))
if __name__=="__main__": main()
