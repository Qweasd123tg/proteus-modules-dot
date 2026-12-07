#!/usr/bin/env python3
"""Unmodified Core/storage processes; one transparent, approved SDK recorder."""
import argparse, ctypes, json, os, re, shutil, signal, sqlite3, struct, subprocess, sys, tempfile
from pathlib import Path
import physical_sdk as g

BASE_SHA="22ae472efda2547b481b25be376dbbd4945515a7aa50c82a069fcf4664914496"
STORE_SHA="c4770c472eb30fa22ad2ad67cf0df5890116993590ec4d01ee2aa18532f3f579"
HELPER_SHA="c8e98b65eb5b72c8580f021f3bf121df1fabf759bc39446524ea3bc07688feb6"
BASE_TREE="98a6c52560be4fa98700363aada25b6c2f340c78"
STORE_TREE="577802b1cde365cfd66a755b64bc67ef6e8ba1e3"
SOURCE="compat-a"
EVENT="same"
OLD="5,-4,10,0"
NEW="5,-4,10,1"
FORMATS=("sqlite","jsonl","sqlite-execution-log","jsonl-execution-log")
SELECTOR={"sqlite":"1","jsonl":"jsonl-v1","sqlite-execution-log":"sqlite-execution-log-v1",
          "jsonl-execution-log":"jsonl-execution-log-v1"}
need=g.need
CANDIDATE_TREE="9625403345a8c47dd06a4f62945102ddbae35401"

def relay(worker,trace):
    # Transparent stdin/stdout of real 0018 SDK. Core owns CWD and format control.
    path=Path(trace)
    def snapshot(sdk,code,error):
        tmp=path.with_suffix(".tmp")
        tmp.write_bytes(g.canonical(dict(cwd=str(Path.cwd()),selector=selector,pid=sdk.pid,
                                         frames=sdk.frames,code=code,stderr=error)))
        tmp.replace(path)
    selector=os.environ[g.TARGET]
    need(selector in SELECTOR.values(),"non-pinned dispatch format")
    with g.SDK(Path(worker),Path.cwd(),{g.TARGET:selector}) as sdk:
        for raw in sys.stdin.buffer:
            response=sdk.exchange_raw(raw)
            if response is None: break
            # The stock broker may exit immediately after a terminal success;
            # capture the matching raw semantic frame before forwarding.
            snapshot(sdk,None,"")
            sys.stdout.buffer.write(response);sys.stdout.buffer.flush()
        code,error=sdk.finish()
        snapshot(sdk,code,error)
        if error: sys.stderr.write(error)
        return 0 if code==0 else 1

class Opens:
    def __init__(self,paths):
        libc=ctypes.CDLL(None,use_errno=True)
        self.fd=libc.inotify_init1(os.O_NONBLOCK|os.O_CLOEXEC)
        need(self.fd>=0,"inotify unavailable")
        self.wds={}
        self.paths={p:label for label,p in paths.items()}
        for p in paths.values():
            wd=libc.inotify_add_watch(self.fd,os.fsencode(p.parent),0x20)
            need(wd>=0,"cannot watch private executable directory")
            self.wds[wd]=p.parent
    def capture(self):
        out=[]
        while True:
            try: raw=os.read(self.fd,65536)
            except BlockingIOError: return out
            offset=0
            while offset<len(raw):
                wd,flags,_,length=struct.unpack_from("iIII",raw,offset);offset+=16
                s=os.fsdecode(raw[offset:offset+length].split(b"\0")[0]);offset+=length
                need(wd in self.wds and not flags&0x4000,"lost monitor evidence")
                event=self.paths.get(self.wds[wd]/s)
                if event:out.append(event)
    def close(self): os.close(self.fd)

def fmt_tag(fmt):
    return fmt+"/v1" if fmt.endswith("-execution-log") else fmt+"-aggregate/v1"

def synthetic_digest(value):
    return g.sha(("{\"values\":["+value+"]}").encode())
def authoritative(root):
    # Ignore SQLite reader scratch exclusively, never nonempty WAL or writer locks.
    return g.durable(g.snapshot(root))
def locate(root):
    return {f for f in root.iterdir() if f.is_dir() and f.name.startswith("aggregate-event-")}
def init(trace):
    return g.get_cfg(trace["frames"][0]["request"])
def response_values(trace):
    return [r["response"] for r in trace["frames"]]
def method_names(trace):
    return [r["request"]["method"] for r in trace["frames"]]

class Harness:
    def __init__(self,base,host,worker):
        self.host=host;self.worker=worker;self.base=base
        self.trace=base/"wire.json"
        self.home=g.mkdir(base/"home")
        self.shim=base/"approved-recorder"
        self.shim.write_text("#!"+sys.executable+"\nimport os,sys\n"
            +"os.execv(sys.executable,[sys.executable,'-B',"+repr(str(Path(__file__).resolve()))
            +",'--relay',"+repr(str(worker))+","+repr(str(self.trace))+"])\n")
        self.shim.chmod(0o700)
        self.pids=[]
        self.worker_ids=[]
    def invoke(self,root,fmt,verb,case,*,value=OLD,source=SOURCE):
        need(not self.trace.exists(),"wire trace reused")
        cmd=[str(self.host),"--root",str(root),"--store-worker",str(self.shim),
             "--store-format",fmt,verb,"--source",source,"--event",EVENT]
        if verb=="run": cmd.extend(("--implementation","fold","--values="+value))
        mon=Opens(dict(core=self.host,store=self.worker))
        try:
            child=subprocess.Popen(cmd,cwd=self.home,env=g.env(self.home)|{"PATH":"/usr/bin:/bin"},
                                   start_new_session=True,stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            self.pids.append((child.pid,g.starttick(child.pid)))
            try: out,err=child.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL);child.communicate(timeout=4);raise
            observed=mon.capture()
        finally: mon.close()
        trace=None
        if self.trace.exists():
            trace=json.loads(self.trace.read_bytes());self.trace.unlink()
            self.worker_ids.append(tuple(trace["pid"]))
            need(trace["selector"]==SELECTOR[fmt],"worker launched with changed format control")
            work=Path(trace["cwd"])
            need(work.parent==root and work in locate(root),"worker bound to wrong physical root")
            need(init(trace)["format"]==fmt_tag(fmt),"wire format mismatch")
            need(os.fsencode(self.base.parent) not in g.canonical(trace["frames"][0]["request"]),
                 "CWD authority path escaped into the request")
        need(not list(self.home.iterdir()),"outside-state writes")
        parsed=json.loads(out) if out else None
        if case=="create":
            methods,mode,obs=["initialize","append_accepted"],"create_new",["core","store","core"]
        elif case=="read":
            methods,mode,obs=["initialize","accepted"],"open_existing",["core","store"]
        elif case=="blocked":
            methods,mode,obs=["initialize"],"open_existing",["core","store"]
        else:
            need(case=="missing","unknown proof phase")
            methods,mode,obs=[],None,["core"]
        need(observed==obs,f"{case} binary openings {observed}, not {obs}")
        need(bool(trace)==bool(methods),"unexpected storage dispatch state")
        if trace:
            need(method_names(trace)==methods and init(trace)["mode"]==mode,"ordering/mode mismatch")
            need(bool(init(trace).get("admission"))==(case=="create" and fmt.endswith("-execution-log")),
                 "admission authority leaked to OpenExisting or legacy")
        if case in ("create","read"):
            need(child.returncode==0 and parsed is not None and not err,"valid call failed")
            got=g.result(trace,tuple(methods),bridged=True)
            if case=="create":
                need(got==parsed["receipt"],"append receipt mismatch")
            else:
                need(got==dict(state="verified_accepted",receipt=parsed["receipt"]),
                     "verified read not exact receipt")
                args=trace["frames"][1]["request"]["params"]["params"]
                expected={"operation_id":parsed["receipt"]["operation_id"]}
                if verb=="run" and fmt.endswith("-execution-log"):
                    expected["expected_input_sha256"]=synthetic_digest(value)
                need(args==expected,"checked/legacy query shape changed")
        else:
            need(child.returncode>0 and parsed is None and bool(err),"negative control exposed output or ran")
            if case=="blocked":
                need(response_values(trace)==[None] and trace["code"]>0,
                     "reserved-empty/opposite-format slot did not reject before ACK")
                need("cannot verify event store" in err.decode(errors="replace"),
                     "wrong durable rejection diagnostic")
            else:
                need("private directory is not admitted or readable" in err.decode(errors="replace"),
                     "missing path unexpectedly repaired")
        normalized=err.replace(os.fsencode(self.base.parent),b"<fixture>")
        worker_diag=None
        if case=="blocked":
            # In the relay's startup-refusal path, the broker may see EOF or
            # observe the exact same failing child exit first. Keep the outer
            # context verbatim and compare independent worker stderr below.
            prefix=rb"(?<=component-v3 initialize request failed: )"
            alternatives=rb"(?:child stdout closed before a frame was received|child process [0-9]+ exited with code 1)"
            normalized,n=re.subn(prefix+alternatives+rb"(?=\n|$)",b"<refused before initialize reply>",normalized)
            need(n==1 and trace["code"]==1 and bool(trace["stderr"]),"unexpected startup diagnostic")
            worker_diag=g.sha(trace["stderr"].encode().replace(os.fsencode(self.base.parent),b"<fixture>"))
        return parsed,trace,dict(observed_process_opens=observed,methods=methods,mode=mode,
             request_reply_sha256=g.sha(g.canonical(trace["frames"])) if trace else None,
             output_sha256=g.sha(out),stderr_sha256=g.sha(normalized),
             initial_refusal_worker_stderr_sha256=worker_diag,exit_code=child.returncode)

def physical(event,fmt):
    kind=fmt.split("-")[0]
    [p]=event.rglob("records."+kind)
    if kind=="jsonl":
        raw=p.read_bytes().splitlines(keepends=True);seal=json.loads(raw[0])
        rows=[(r["seq"],r["id"],r["record"]) for r in map(json.loads,raw[1:])]
        prefix,sep,field=raw[0].rpartition(b',"seal":')
        need(sep and g.sha(prefix+b"}")==seal["seal"] and
             field==json.dumps(seal["seal"]).encode()+b"}\n" and
             g.sha(b"".join(raw[1:]))==seal["prefix"] and all(l.endswith(b"\n") for l in raw)
             and int(seal["head"],16)==len(rows) and int(seal["end"],16)==sum(map(len,raw))
             and seal["format"]==fmt_tag(fmt),"not an authenticated physical JSONL extent")
        identity=(seal["scope"],seal["log"],seal["generation"])
    else:
        # Independent physical oracle never opens the real WAL database.
        with tempfile.TemporaryDirectory(prefix="physical-",dir=event.parent.parent) as td:
            q=Path(td)/p.name
            shutil.copy2(p,q)
            wal=p.with_name(p.name+"-wal")
            if wal.exists(): shutil.copy2(wal,Path(str(q)+"-wal"))
            db=sqlite3.connect(str(q))
            try:
                [(scope,log,actual,inc,head)]=db.execute(
                    "SELECT scope,log_id,format,incarnation,head FROM record_store_identity").fetchall()
                rows=[(seq,key,json.loads(payload)) for seq,key,payload in db.execute(
                    "SELECT sequence,record_id,payload FROM journal ORDER BY sequence")]
            finally:db.close()
            need(actual==fmt_tag(fmt) and head==len(rows),"not an authenticated SQLite head")
            identity=(scope,log,inc)
    return p,identity,rows

def evidence(event,fmt,receipt):
    p,identity,rows=physical(event,fmt)
    n=2 if fmt.endswith("-execution-log") else 1
    need(len(rows)==n and [row[0] for row in rows]==list(range(1,n+1)),"bad physical head")
    if n==2:
        need([x[2]["fact"]["type"] for x in rows]==["admitted","result_accepted"] and
             rows[1][2]["fact"]["candidate"]==receipt["accepted"],"wrong physical facts")
    else:
        need(rows[0][2]==dict(expected_sequence=0,accepted=receipt["accepted"]),
             "legacy bytes changed")
    need(rows[-1][1]==receipt["operation_id"],"persisted another completion operation")
    return dict(root=event.name,head=n,slot=g.identity(p),durable=authoritative(event),
                row_identity=g.sha(g.canonical(rows)),authority=identity)


def scenario(base,host,worker,fmt):
    h=Harness(base,host,worker)
    left,right,reserved=[g.mkdir(base/name) for name in ("left","right","reserved")]
    roots=[left,right,reserved]
    marker={}
    for root in roots:
        other=g.mkdir(root/"user-history")
        p=other/"v21-test-only.jsonl"
        p.write_bytes(b'{"ordinary_history":"untouched"}\n')
        marker[root]=authoritative(other)
    observations={}
    def execute(label,root,verb,case,*,value=OLD,source=SOURCE,storage_fmt=fmt):
        out,tr,obs=h.invoke(root,storage_fmt,verb,case,value=value,source=source)
        observations[label]=obs
        return out,tr
    def numeric(out,total,value):
        candidate=out["receipt"]["accepted"]
        need(candidate["input_sha256"]==synthetic_digest(value) and
             candidate["result"]==dict(count=4,min=-4,max=10,sum=total),"typed result mismatch")

    empty_left,empty_right=authoritative(left),authoritative(right)
    execute("missing_left_show",left,"show","missing")
    need(authoritative(left)==empty_left and not locate(left),"show implicitly created the event")

    a,ta=execute("seed_left",left,"run","create");numeric(a,11,OLD)
    [event_a]=locate(left)
    snap_a=evidence(event_a,fmt,a["receipt"])
    execute("absent_on_other_root",right,"show","missing")
    need(authoritative(right)==empty_right and not locate(right),"read crossed or created alternate root")

    b,tb=execute("seed_same_id_other_root",right,"run","create",value=NEW);numeric(b,12,NEW)
    [event_b]=locate(right)
    snap_b=evidence(event_b,fmt,b["receipt"])
    need(a["execution_id"]==b["execution_id"] and a["receipt"]["operation_id"]==b["receipt"]["operation_id"]
         and snap_a["authority"]==snap_b["authority"] and event_a.name==event_b.name
         and snap_a["slot"]!=snap_b["slot"] and snap_a["row_identity"]!=snap_b["row_identity"],
         "same logical key across approved roots not physically separate")
    need(ta["cwd"]==str(event_a) and tb["cwd"]==str(event_b),"creator cwd drift")

    for suffix,root,event,value,expected,snap in [("left",left,event_a,OLD,a,snap_a),("right",right,event_b,NEW,b,snap_b)]:
        for verb in ("show","run"):
            out,tr=execute(f"{suffix}_cold_{verb}",root,verb,"read",value=value)
            need(out==expected and tr["cwd"]==str(event),"cold target/receipt mismatch")
            need(evidence(event,fmt,out["receipt"])==snap,"read or duplicate changed stable state")

    empty=g.mkdir(reserved/event_a.name)
    empty_before=authoritative(reserved)
    for verb in ("show","run"):
        _,trace=execute("reserved_empty_"+verb,reserved,verb,"blocked")
        need(trace["cwd"]==str(empty) and authoritative(reserved)==empty_before and not list(empty.iterdir()),
             "reserved empty namespace was repaired or crossed")

    # An alternate format is a different decoder, not a second identity.
    alternate=fmt.removesuffix("-execution-log") if fmt.endswith("-execution-log") else fmt+"-execution-log"
    _,tr=execute("same_namespace_other_format",left,"run","blocked",storage_fmt=alternate)
    need(tr["cwd"]==str(event_a) and evidence(event_a,fmt,a["receipt"])==snap_a,
         "alternate codec opened/changed another reservation")

    # Only logical source changes here; same root, event token, worker and backend.
    c,tc=execute("different_source_same_root",left,"run","create",source="compat-b",value=NEW)
    [event_c]=locate(left)-{event_a}
    numeric(c,12,NEW)
    snap_c=evidence(event_c,fmt,c["receipt"])
    need(c["execution_id"]!=a["execution_id"] and c["receipt"]["operation_id"]!=a["receipt"]["operation_id"]
         and snap_c["authority"][0]!=snap_a["authority"][0] and tc["cwd"]==str(event_c),
         "logical source namespace collided")
    out,tr=execute("different_source_cold_show",left,"show","read",source="compat-b")
    need(out==c and tr["cwd"]==str(event_c) and evidence(event_c,fmt,c["receipt"])==snap_c,
         "alternate logical source not cold-reopened")
    for event,receipt,snap in [(event_a,a["receipt"],snap_a),(event_b,b["receipt"],snap_b)]:
        need(evidence(event,fmt,receipt)==snap,"a later namespace probe changed an original result")
    need(all(authoritative(path/"user-history")==files for path,files in marker.items()),
         "ordinary history unexpectedly changed")
    need(len(set(h.pids))==len(h.pids) and len(set(h.worker_ids))==len(h.worker_ids),
         "probes were not independent cold processes")
    return dict(phases=observations,cold_hosts=len(h.pids),sdk_processes=len(h.worker_ids),
                alternate_physical_root_distinct_log_inode=True,
                alternate_source_distinct_log_and_scope=True,
                original_durable_bytes_and_history_unchanged=True,
                expected_rows_per_completed_event=snap_a["head"])


def main():
    if len(sys.argv)>1 and sys.argv[1]=="--relay": return relay(*sys.argv[2:])
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("core",type=Path);ap.add_argument("worker",type=Path);ap.add_argument("receipt",type=Path)
    ap.add_argument("--core-sha",default=BASE_SHA)
    ap.add_argument("--core-tree",default=BASE_TREE)
    ap.add_argument("--scratch",type=Path,required=True)
    a=ap.parse_args()
    need(a.core_tree in (BASE_TREE,CANDIDATE_TREE) and
         re.fullmatch("[0-9a-f]{64}",a.core_sha) is not None,"unrecognized Core tree or SHA")
    need(a.core_tree!=BASE_TREE or a.core_sha==BASE_SHA,"wrong baseline binary receipt")
    core=a.core.resolve(strict=True);worker=a.worker.resolve(strict=True)
    need(g.digest(core)==a.core_sha and g.digest(worker)==STORE_SHA and
         g.digest(Path(g.__file__))==HELPER_SHA,"unsealed pinned inputs")
    root=a.scratch.resolve(strict=True)
    need(shutil.disk_usage(root).free>=1024**3 and shutil.disk_usage("/tmp").free>=536*1024**2,
         "insufficient scratch for local native fixture")
    with tempfile.TemporaryDirectory(prefix="05m-namespaces-",dir=root) as temp:
        base=Path(temp);exes=g.mkdir(base/"exes")
        exe=exes/"host";wr=g.mkdir(exes/"store-bin")/"store"
        for src,dst in [(core,exe),(worker,wr)]:
            # Reuse input bytes through uniquely watched paths where possible.
            if src.stat().st_dev==dst.parent.stat().st_dev and src.stat().st_mode&0o100:
                os.link(src,dst)
            else: shutil.copy2(src,dst);dst.chmod(0o700)
        rows={fmt:scenario(g.mkdir(base/fmt),exe,wr,fmt) for fmt in FORMATS}
        need(g.digest(exe)==g.digest(core)==a.core_sha and g.digest(wr)==g.digest(worker)==STORE_SHA,
             "a native binary changed")
    report=dict(binary_sha256=dict(core=a.core_sha,worker=STORE_SHA),
                source_tree=dict(core=a.core_tree,worker=STORE_TREE),
                cases=rows,scope="private Core namespace ownership under stock processes",
                normalization="synthetic temporary root spelling and equivalent initial EOF/exit-1 observation only; real worker diagnostic compared separately")
    with a.receipt.open("x") as f: json.dump(report,f,indent=2,sort_keys=True);f.write("\n")
    print(json.dumps(dict(total_cold_hosts=sum(v["cold_hosts"] for v in rows.values()),
                          total_sdk_processes=sum(v["sdk_processes"] for v in rows.values()))))
    return 0

if __name__=="__main__":raise SystemExit(main())
