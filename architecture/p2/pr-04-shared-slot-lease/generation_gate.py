#!/usr/bin/env python3
"""Run only the sealed 05f Core + 0013 worker on synthetic disposable stores."""
import argparse, copy, ctypes, hashlib, json, os, re, select, shutil, signal, sqlite3
import struct, subprocess, sys, tempfile, time, uuid
from pathlib import Path

CORE_SHA = "e188e7918b03fbfbec3cc2a0e115cb3a217eef539f513fa16d4c5298e3892382"
WORKER_SHA = "3414445092caf2b7fa4e9d273628dde8670449255970f34fe44db4c2b4aed5fb"
TARGET = "PROTEUS_INTERNAL_RECORD_STORE"
KNOWN_RESULT = dict(count=4,min=-4,max=10,sum=11)

def need(p,msg):
    if not p: raise RuntimeError(msg)
def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",",":")).encode()
def sha(x): return hashlib.sha256(x).hexdigest()
def digest(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def mkdir(p):
    p.mkdir(mode=0o700); return p
def get_cfg(req): return req["params"]["exports"][0]["module_config"]
def identity(p): return [p.stat().st_dev,p.stat().st_ino]
def snapshot(p):
    return {str(f.relative_to(p)):digest(f) if f.is_file() else None for f in sorted(p.rglob("*"))}
def durable(snap):
    # SQLite read connection may initialize operational SHM and a zero-byte WAL.
    # Never exclude a WAL carrying any bytes (could be the only durable data).
    return {k:v for k,v in snap.items()
            if not (k.endswith("/records.sqlite-shm") or
                    (k.endswith("/records.sqlite-wal") and v==sha(b"")))}
def equivalent(a,b):
    return durable(a)==durable(b)
def changed(a,b):
    return [k for k in sorted(set(a)|set(b)) if a.get(k,"missing")!=b.get(k,"missing")]
def env(home):
    return {**{k:str(home) for k in ("HOME","TMPDIR","XDG_STATE_HOME","XDG_CACHE_HOME",
                                   "XDG_CONFIG_HOME","XDG_DATA_HOME")},"LANG":"C"}
def starttick(pid): return Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()[19]

class Monitor:
    def __init__(self,path,mask):
        libc=ctypes.CDLL(None,use_errno=True)
        self.fd=libc.inotify_init1(os.O_CLOEXEC|os.O_NONBLOCK)
        need(self.fd>=0,"inotify unavailable")
        need(libc.inotify_add_watch(self.fd,os.fsencode(path),mask)>=0,"cannot watch "+str(path))
    def drain(self):
        out=[]
        while True:
            try: raw=os.read(self.fd,65536)
            except BlockingIOError: return out
            i=0
            while i<len(raw):
                wd,mask,_,n=struct.unpack_from("iIII",raw,i);i+=16
                need(wd>=0 and not mask&0x4000,"inotify evidence lost")
                out.append((mask,raw[i:i+n].split(b"\0")[0].decode()));i+=n
    def close(self): os.close(self.fd)

class SDK:
    MAX = 64*1024
    def __init__(self,path,event_dir,worker_env):
        self.p=subprocess.Popen([str(path)],cwd=event_dir,env=worker_env,stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
        self.buf=b""
        self.frames=[]
        self.pid=(self.p.pid,starttick(self.p.pid))
    def __enter__(self): return self
    def __exit__(self,*exc):
        if self.p.poll() is None: self.p.kill()
        self.p.wait(timeout=3)
        for f in (self.p.stdin,self.p.stdout,self.p.stderr): f.close()
    def line(self):
        end=time.monotonic()+5
        while b"\n" not in self.buf:
            remain=end-time.monotonic()
            need(remain>0 and select.select([self.p.stdout],[],[],remain)[0],"SDK timeout")
            part=os.read(self.p.stdout.fileno(),4096)
            if not part:
                need(not self.buf,"truncated SDK frame")
                return None
            self.buf+=part
            need(len(self.buf)<=self.MAX,"oversized SDK reply")
        raw,self.buf=self.buf.split(b"\n",1)
        return raw+b"\n"
    def exchange_raw(self,raw):
        req=json.loads(raw)
        self.p.stdin.write(raw)
        reply=self.line()
        value=json.loads(reply) if reply is not None else None
        if value is not None:
            need(value.get("jsonrpc")=="2.0" and value.get("id")==req["id"] and "method" not in value,
                 "callback, invalid, or foreign SDK response")
        self.frames.append(dict(request=req,response=value))
        return reply
    def exchange(self,req):
        r=self.exchange_raw(canonical(req)+b"\n")
        return json.loads(r) if r else None
    def finish(self):
        self.p.stdin.close()
        need(self.line() is None,"unexpected unsolicited SDK frame")
        rc=self.p.wait(timeout=5)
        return rc, self.p.stderr.read().decode(errors="replace")

def bridge(worker,trace):
    # Cwd and the format selector are precisely those supplied by stock Core.
    fmt=os.environ[TARGET]
    need(fmt in ("sqlite-execution-log-v1","jsonl-execution-log-v1"),"unexpected format switch")
    def seal(sdk,rc,err):
        tmp=Path(trace+'.tmp')
        tmp.write_bytes(canonical(dict(pid=sdk.pid,frames=sdk.frames,code=rc,stderr=err)))
        tmp.replace(trace)
    with SDK(Path(worker),Path.cwd(),{TARGET:fmt}) as sdk:
        for raw in sys.stdin.buffer:
            reply=sdk.exchange_raw(raw)
            if reply is None: break
            # Core may terminate its broker immediately after a successful reply.
            seal(sdk,None,"")
            sys.stdout.buffer.write(reply);sys.stdout.buffer.flush()
        rc,err=sdk.finish()
        seal(sdk,rc,err)
        if err: sys.stderr.write(err)
        return 0 if rc==0 else 1

def run_core(exe,worker,root,home,kind,verb,work,label):
    trace=work/(label+".wire.json");shim=work/(label+"-bridge")
    shim.write_text("#!"+sys.executable+"\nimport os,sys\nos.environ['PYTHONDONTWRITEBYTECODE']='1'\n"
                    +"os.execv(sys.executable,[sys.executable,'-B',"+repr(str(Path(__file__).resolve()))
                    +",'--bridge',"+repr(str(worker))+","+repr(str(trace))+"])\n")
    shim.chmod(0o700)
    cmd=[str(exe),"--root",str(root),"--store-worker",str(shim),"--store-format",kind+"-execution-log",
         verb,"--source","generation-gate","--event","canonical"]
    if verb=="run":cmd+=["--implementation","fold","--values=5,-4,10,0"]
    # One host inode open at initial exec; any provider started by Core is a
    # second exec of the same inode. Ordering-critical seed checked below by
    # real worker append and output rather than relying on open counts.
    mon=Monitor(exe.parent,0x20)
    try:
        p=subprocess.Popen(cmd,cwd=home,env=env(home),stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        ticks=starttick(p.pid)
        try: out,err=p.communicate(timeout=18)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=5);raise
        opens=[n for _,n in mon.drain() if n==exe.name]
    finally: mon.close()
    need(trace.exists(),f"bridge produced no trace code={p.returncode} stderr={err!r}")
    wire=json.loads(trace.read_bytes())
    need(not list(home.iterdir()),"unexpected HOME effects")
    return dict(code=p.returncode,stdout=out.decode(),stderr=err.decode(),opens=opens,pid=[p.pid,ticks],**{"wire":wire})

def physical(root,kind):
    [p]=root.rglob("records."+kind)
    if kind=="jsonl":
        lines=p.read_bytes().splitlines(keepends=True);header=json.loads(lines[0])
        need(header["format"]==kind+"-execution-log/v1" and int(header["head"],16)==len(lines)-1
             and int(header["end"],16)==sum(map(len,lines)) and all(l.endswith(b"\n") for l in lines)
             and header["prefix"]==sha(b"".join(lines[1:])),"unsealed synthetic physical JSONL")
        raw,delim,tail=lines[0].rpartition(b',"seal":')
        need(delim and sha(raw+b"}")==header["seal"] and
             tail==json.dumps(header["seal"]).encode()+b"}\n","JSONL seal digest")
        rows=[(f["seq"],f["id"],f["record"]) for f in map(json.loads,lines[1:])]
        header=dict(scope=header["scope"],log_id=header["log"],incarnation=header["generation"])
    else:
        with tempfile.TemporaryDirectory(prefix="generation-sqlite-copy-") as td:
            tmp=Path(td)/p.name;shutil.copy2(p,tmp)
            w=p.with_name(p.name+"-wal")
            if w.exists(): shutil.copy2(w,Path(str(tmp)+"-wal"))
            db=sqlite3.connect(str(tmp))
            try:
                [(scope,log,inc,fmt,head)]=db.execute(
                    "SELECT scope,log_id,incarnation,format,head FROM record_store_identity").fetchall()
                rows=[(idx,op,json.loads(body)) for idx,op,body in db.execute(
                    "SELECT sequence,record_id,payload FROM journal ORDER BY sequence")]
            finally: db.close()
            need(fmt==kind+"-execution-log/v1" and head==len(rows),"unverified physical SQLite head")
        header=dict(scope=scope,log_id=log,incarnation=inc)
    return p,header,rows

def sdk_session(worker,event,kind,reqs):
    with SDK(worker,event,{TARGET:kind+"-execution-log-v1"}) as sdk:
        for req in reqs:
            r=sdk.exchange(req)
            if r is None or "error" in r: break
        code,err=sdk.finish()
        return dict(code=code,stderr=err,pid=sdk.pid,frames=sdk.frames)

def result(rec,ms,*,bridged=False):
    fs=rec["frames"]
    need((rec["code"]==0 or (bridged and rec["code"] is None)) and rec["stderr"]=="" and [f["request"]["method"] for f in fs]==list(ms)
         and all(f["response"] is not None and "result" in f["response"] for f in fs),
         "SDK happy-path failure "+repr(rec))
    manifest=fs[0]["response"]["result"]
    need(manifest["exports"][0]["slot"]=="record_store","wrong production SDK manifest")
    return fs[-1]["response"]["result"]
def refusal(rec):
    need(rec["code"]>0 and [f["request"]["method"] for f in rec["frames"]]==["initialize"]
         and rec["frames"][0]["response"] is None,"did not reject before manifest/callback: "+repr(rec))
    cfg=get_cfg(rec["frames"][0]["request"])
    expected="RecordStore identity mismatch" if cfg["format"].startswith("sqlite-") else "invalid RecordStore seal"
    need(expected in rec["stderr"],"no physical identity diagnostic "+repr(rec))

def case(exe,worker,kind,work):
    home=mkdir(work/"home");a=mkdir(work/"a");b=mkdir(work/"b")
    seed=run_core(exe,worker,a,home,kind,"run",work,"seed-a")
    expect=json.loads(seed["stdout"])
    need(seed["code"]==0 and seed["stderr"]=="","stock seed failed")
    rec_a=result(seed["wire"],("initialize","append_accepted"),bridged=True)
    need(expect["receipt"]==rec_a and rec_a["sequence"]==2 and rec_a["accepted"]["result"]==KNOWN_RESULT,
         "wrong stock A receipt")
    clean_a=run_core(exe,worker,a,home,kind,"show",work,"clean-a")
    need(clean_a["code"]==0 and not clean_a["stderr"] and clean_a["stdout"]==seed["stdout"]
         and clean_a["opens"]==["host"] and result(clean_a["wire"],("initialize","accepted"),bridged=True)
         =={"state":"verified_accepted","receipt":rec_a},"stock A reopen altered receipt")
    [event_a]=a.iterdir();event_b=mkdir(b/event_a.name)
    init_a,append_a=(f["request"] for f in seed["wire"]["frames"])
    open_a,accepted=(f["request"] for f in clean_a["wire"]["frames"])
    gen_a=get_cfg(init_a)["binding"]["generation"]
    gen_b=str(uuid.uuid5(uuid.UUID(gen_a),"Proteus synthetic generation B"))
    need(gen_a!=gen_b,"generation did not change")
    init_b=copy.deepcopy(init_a);open_b=copy.deepcopy(open_a);append_b=copy.deepcopy(append_a)
    get_cfg(init_b)["binding"]["generation"]=gen_b
    get_cfg(init_b)["admission"]["generation"]=gen_b
    get_cfg(open_b)["binding"]["generation"]=gen_b
    append_b["params"]["params"]["row"]["generation"]=gen_b
    a_path,a_header,rows_a=physical(a,kind)
    need(all(r[2]["generation"]==gen_a for r in rows_a) and a_header["incarnation"]==gen_a,
         "A generation not physically sealed")
    before_a=snapshot(a)

    born_b=sdk_session(worker,event_b,kind,[init_b])
    result(born_b,("initialize",))
    b_path,b_header,b_h1=physical(b,kind)
    need(b_header==dict(a_header,incarnation=gen_b) and [r[0] for r in b_h1]==[1]
         and b_h1[0][2]["generation"]==gen_b,"genuine B H1 missing")
    aid=identity(a_path);bid=identity(b_path)
    need(aid!=bid and digest(a_path)!=digest(b_path),"generation B not a distinct physical log")
    monitored=[(a,Monitor(a_path,0x002|0x004|0x008|0x400|0x800)),(b,Monitor(b_path,0x002|0x004|0x008|0x400|0x800))]
    before_b=snapshot(b)
    controls={}
    try:
        def stale_cli(phase,verb,b_state):
            rec=run_core(exe,worker,b,home,kind,verb,work,f"stale-b-{phase}-{verb}")
            need(rec["code"]>0 and rec["stdout"]=="" and rec["stderr"]!="" and rec["opens"]==["host"],
                 "stale stock Core projected or started a provider: "+repr(rec))
            fs=rec["wire"]["frames"]
            need(fs and fs[0]["request"]==open_a,"stock stale CLI did not present same open A")
            refusal(rec["wire"])
            rec["transient_tree_changes"]=changed(b_state,snapshot(b))
            need(equivalent(snapshot(b),b_state),"stale CLI changed durable files/bytes")
            return rec
        for verb in ("show","run"):
            controls[f"A_to_B_H1_{verb}"]=stale_cli("H1",verb,before_b)
        reverse=sdk_session(worker,event_a,kind,[open_b])
        refusal(reverse);need(equivalent(snapshot(a),before_a),"B to A changed durable files/bytes")
        reverse["transient_tree_changes"]=changed(before_a,snapshot(a))
        controls["B_to_A_H2_open"]=reverse
        unconfirmed=sdk_session(worker,event_b,kind,[open_b,accepted])
        need(result(unconfirmed,("initialize","accepted"))=={"state":"unconfirmed"},
             "bound B H1 did not return unconfirmed")
        need(equivalent(snapshot(b),before_b) and physical(b,kind)[2]==b_h1,"B H1 clean reopen changed files/bytes")
        unconfirmed["transient_tree_changes"]=changed(before_b,snapshot(b))
        controls["B_to_B_H1_open"]=unconfirmed
        need(all(not m.drain() for _,m in monitored),"write/metadata events on primary during H1 read probes")
        # Same physical H1 slot. The gB creator already exited (not contention).
        # Submit fully valid gA init+H1 to the occupied pathname; gA was used
        # successfully in root A, so a schema/identity construction failure is
        # not the expected discriminator. Never mutate/rename the slot.
        lock=b_path.parent.with_name("."+b_path.parent.name+".write.lock")
        lock_key=str(lock.relative_to(b))
        lock_inode=identity(lock)
        baseline=snapshot(b)
        rec=sdk_session(worker,event_b,kind,[init_a])
        need(rec["code"]>0 and rec["frames"]==[dict(request=init_a,response=None)]
             and "File exists (os error 17)" in rec["stderr"]
             and "active writer" not in rec["stderr"],
             "same-slot generation collision did not reach create_dir/EEXIST: "+repr(rec))
        need(lock.read_text()==f"pid={rec['pid'][0]}\n",
             "same-slot contender did not acquire the actual writer lock")
        rec["tree_changes"]=changed(baseline,snapshot(b))
        need(all(k==lock_key for k in rec["tree_changes"])
             and physical(b,kind)[2]==b_h1 and identity(b_path)==bid and identity(lock)==lock_inode,
             "rejected CreateNew changed more than the diagnostic PID")
        controls["B_occupied_CreateNew_gA_over_gB"]=rec
        need(all(not m.drain() for _,m in monitored),
             "physical primary opened writable during rejected CreateNew")
        # Same authorized gB bind, authentic terminal envelope and real Fold,
        # but actual completion row has gA, unchanged otherwise.
        wrong=copy.deepcopy(append_b)
        wrong["params"]["params"]["row"]["generation"]=gen_a
        need(wrong==append_a,"wrong-generation completion differs in another field")
        baseline=snapshot(b)
        rec=sdk_session(worker,event_b,kind,[open_b,wrong])
        fs=rec["frames"]
        need(rec["code"]==0 and not rec["stderr"] and len(fs)==2
             and fs[0]["request"]==open_b
             and "result" in fs[0]["response"] and fs[1]["request"]==wrong
             and fs[1]["response"]==dict(jsonrpc="2.0",id=wrong["id"],error=dict(
                 code=-32000,message="execution log attribution or physical row identity mismatch")),
             "wrong-generation H2 did not reach semantic Fold refusal: "+repr(rec))
        rec["tree_changes"]=changed(baseline,snapshot(b))
        need(equivalent({k:v for k,v in baseline.items() if k!=lock_key},
                        {k:v for k,v in snapshot(b).items() if k!=lock_key})
             and physical(b,kind)[2]==b_h1 and identity(b_path)==bid and identity(lock)==lock_inode,
             "wrong-generation H2 changed durable facts/identity")
        rec["primary_inotify"]=[m.drain() for _,m in monitored]
        need(all(not mask&(0x002|0x400|0x800)
                 for events in rec["primary_inotify"] for mask,_ in events),
             "wrong-generation H2 touched primary bytes/path")
        controls["B_occupied_gB_bind_with_gA_terminal"]=rec
        # Independent post-terminal reader after the rejected writer exits,
        # not a same-process cache or open-transaction claim.
        rec=sdk_session(worker,event_b,kind,[open_b,accepted])
        need(result(rec,("initialize","accepted"))=={"state":"unconfirmed"},
             "wrong-generation H2 became a false accepted result")
        need(physical(b,kind)[2]==b_h1 and identity(b_path)==bid
             and all(not m.drain() for _,m in monitored),
             "recovery did not preserve exact H1")
        controls["B_occupied_cold_read_after_wrong_generation"]=rec
        writer_b=sdk_session(worker,event_b,kind,[open_b,append_b])
        need(result(writer_b,("initialize","append_accepted"))==rec_a,
             "correct bound B could not append through stock SDK")
        controls["B_to_B_complete"]=writer_b
        for _,m in monitored: m.drain()
        b2=physical(b,kind)[2]
        equivalent_rows=copy.deepcopy(rows_a)
        for _,_,row in equivalent_rows: row["generation"]=gen_b
        need(b2==equivalent_rows,"B physical H2 differs except generation")
        before_b2=snapshot(b)
        for verb in ("show","run"):
            controls[f"A_to_B_H2_{verb}"]=stale_cli("H2",verb,before_b2)
        accepted_b=sdk_session(worker,event_b,kind,[open_b,accepted])
        need(result(accepted_b,("initialize","accepted"))==
             {"state":"verified_accepted","receipt":rec_a},"correct bound B reopen lost receipt")
        accepted_b["transient_tree_changes"]=changed(before_b2,snapshot(b))
        controls["B_to_B_H2_open"]=accepted_b
        need(equivalent(snapshot(a),before_a) and equivalent(snapshot(b),before_b2) and physical(b,kind)[2]==b2,
             "reads did not preserve physical sealed two-fact logs")
        need(all(not m.drain() for _,m in monitored),"write/metadata events on primary during H2 read probes")
        need(identity(a_path)==aid and identity(b_path)==bid,"native read replaced a primary")
    finally:
        for _,m in monitored: m.close()
    ids=[tuple(r.get("wire",r)["pid"]) for r in [seed,clean_a,born_b,*controls.values()]]
    need(len(set(ids))==len(ids),"not independent native worker processes")
    return dict(stock_A_seed=seed,stock_A_reopen=clean_a,B_born=born_b,
                cases=controls,generations=[gen_a,gen_b],primary_identities=[aid,bid],
                A_snapshot=before_a,B_H1_snapshot=before_b,B_H2_snapshot=before_b2,
                match_projection=rec_a,distinct_native_workers=len(ids),
                physical_facts_A=rows_a,physical_facts_B=b2,
                primary_modified_in_read_only_probes=False,exact_final_durable_tree_preserved_on_reads=True)

def main():
    if len(sys.argv)>1 and sys.argv[1]=="--bridge":
        need(len(sys.argv)==4,"wrong bridge argv")
        return bridge(*sys.argv[2:])
    ap=argparse.ArgumentParser()
    ap.add_argument("core",type=Path);ap.add_argument("worker",type=Path);ap.add_argument("receipt",type=Path)
    ap.add_argument("--core-sha256",help="SHA-256 of independently sealed Core 05f")
    ap.add_argument("--worker-sha256",help="SHA-256 of independently sealed candidate worker")
    ap.add_argument("--worker-pin",help="source pin label of independently sealed candidate worker")
    ap.add_argument("--compact",type=Path,help="write shareable summary (no raw process details)")
    args=ap.parse_args();h=args.core.resolve(strict=True);w=args.worker.resolve(strict=True)
    need(bool(args.worker_sha256)==bool(args.worker_pin),"candidate hash and pin must be supplied together")
    core_sha=args.core_sha256 or CORE_SHA
    need(re.fullmatch(r"[0-9a-f]{64}",core_sha) is not None,"need exact lowercase Core SHA-256")
    worker_sha=args.worker_sha256 or WORKER_SHA
    worker_pin=args.worker_pin or "0013/6cf48a4b35"
    need(re.fullmatch(r"[0-9a-f]{64}",worker_sha) is not None,"need exact lowercase worker SHA-256")
    need(re.fullmatch(r"[A-Za-z0-9._+/-]{1,120}",worker_pin) is not None,"invalid worker label")
    need(args.compact is None or args.compact.resolve()!=args.receipt.resolve(),"separate output paths required")
    need(digest(h)==core_sha and digest(w)==worker_sha,"wrong binary bytes")
    with tempfile.TemporaryDirectory(prefix="native-generation-isolated-") as s:
        base=Path(s);exes=mkdir(base/"exe");exe=exes/"host";shutil.copy2(h,exe);exe.chmod(0o700)
        need(digest(exe)==core_sha,"pinned copy mismatch")
        checks={k:case(exe,w,k,mkdir(base/k)) for k in ("sqlite","jsonl")}
        need(digest(h)==digest(exe)==core_sha and digest(w)==worker_sha,"binary mutated")
    report=dict(source_pins=dict(core="3275258",worker=worker_pin),
                binary_sha256=dict(core=core_sha,worker=worker_sha),cases=checks,
                limitation="valid artificial incarnations in independent roots; same-slot probes reject new admission and mismatched completion; no generation rollover")
    with args.receipt.open("x") as f: json.dump(report,f,indent=2,sort_keys=True);f.write("\n")
    if args.compact:
        brief={k:report[k] for k in ("source_pins","binary_sha256","limitation")}
        brief["cases"]={}
        for k,v in checks.items():
            stale={key:x for key,x in v["cases"].items() if key.startswith(("A_to_B_","B_to_A_"))}
            controls={key:x for key,x in v["cases"].items() if key.startswith("B_to_B_")}
            brief["cases"][k]=dict(
                distinct_native_worker_instances=v["distinct_native_workers"],
                physical_primary_identities_distinct=(v["primary_identities"][0]!=v["primary_identities"][1]),
                sealed_generations_distinct=(v["generations"][0]!=v["generations"][1]),
                authoritative_facts_after_positive={which:[r[2]["fact"]["type"]
                    for r in v["physical_facts_"+which]] for which in ("A","B")},
                stale_rejections={key:dict(
                    before_initialization_ack=not (t:=x.get("wire",x))["frames"][0]["response"],
                    requests=[f["request"]["method"] for f in t["frames"]],
                    no_provider_exec=(x["opens"]==["host"]) if "opens" in x else None,
                    no_callback_frame=all(f["response"] is None for f in t["frames"]))
                    for key,x in stale.items()},
                positive_controls=dict(
                    stock_A_cold_read_state=v["stock_A_reopen"]["wire"]["frames"][-1]["response"]["result"]["state"],
                    B_H1_cold_read_state=controls["B_to_B_H1_open"]["frames"][-1]["response"]["result"]["state"],
                    B_completion_sequence=controls["B_to_B_complete"]["frames"][-1]["response"]["result"]["sequence"],
                    B_H2_cold_read_state=controls["B_to_B_H2_open"]["frames"][-1]["response"]["result"]["state"],
                    equivalent_numeric_result=v["match_projection"]["accepted"]["result"]),
                same_slot=dict(
                    create_new_rejected_when_unoccupied_by_writer="File exists (os error 17)" in
                        v["cases"]["B_occupied_CreateNew_gA_over_gB"]["stderr"],
                    wrong_generation_terminal_code=v["cases"]["B_occupied_gB_bind_with_gA_terminal"][
                        "frames"][-1]["response"]["error"]["code"],
                    cold_read_after_rejected_terminal_state=v["cases"][
                        "B_occupied_cold_read_after_wrong_generation"]["frames"][-1]["response"]["result"]["state"]),
                primary_changed_during_read_probe=v["primary_modified_in_read_only_probes"],
                durable_bytes_unchanged_for_read_probes=v["exact_final_durable_tree_preserved_on_reads"],
                read_probe_transient_names=sorted({Path(name).name for x in v["cases"].values()
                                                    for name in x.get("transient_tree_changes",[])}))
        with args.compact.open("x") as f: json.dump(brief,f,indent=2,sort_keys=True);f.write("\n")
    print("SQLite and JSONL: stale rejected before initialize ACK, correct bindings reopened, exact durable bytes preserved")
    return 0

if __name__=="__main__": sys.exit(main())
