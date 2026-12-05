"""Black-box 05 dual-store acceptance using only disposable, private synthetic event roots."""
import argparse, hashlib, json, os, signal, sqlite3, subprocess, sys, tempfile
from contextlib import closing
from pathlib import Path

def require(condition, reason):
    if not condition: raise RuntimeError(reason)

def sha(b): return hashlib.sha256(b).hexdigest()
def canonical(v): return json.dumps(v, sort_keys=True, separators=(",", ":")).encode()
def filehash(p):
    with p.open("rb") as f: return hashlib.file_digest(f, "sha256").hexdigest()
def private(p): p.mkdir(mode=0o700); return p

# All trace entries omit parameters, identities, document content, paths, and stdout/stderr.
SHIM = r'''
import hashlib,json,os,subprocess,sys
def ck(b,m):
    if not b: raise RuntimeError(m)
def digest(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def note(**v):
    with open(trace,"a",encoding="ascii") as f: f.write(json.dumps(v)+"\n")
def serve():
    proc=subprocess.Popen([worker],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    fmt=mode=None
    try:
        for line in sys.stdin.buffer:
            req=json.loads(line); method=req.get("method")
            if method=="initialize":
                cfg=req["params"]["exports"][0]["module_config"]
                mode,fmt=cfg["mode"],cfg["format"]
            ck(method in ("initialize","accepted","append_accepted"),"unexpected host method")
            note(t="call",m=method,mode=mode,fmt=fmt)
            if method=="append_accepted" and drop_before:
                note(t="not_forwarded");break
            proc.stdin.write(line);proc.stdin.flush();raw=proc.stdout.readline()
            if not raw: note(t="eof",m=method); break
            reply=json.loads(raw)
            if "method" in reply: note(t="callback"); break
            ck(reply["id"]==req["id"],"unmatched reply ID")
            if "error" in reply: state="error"
            else: state=reply["result"].get("state","ok")
            note(t="reply",m=method,s=state)
            if method=="append_accepted" and lose:
                result=reply.get("result",{});ck(result.get("sequence")==1,"no genuine committed reply")
                note(t="lost",h=digest(result));break
            sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
    finally:
        proc.stdin.close()
        try: proc.wait(timeout=3)
        except subprocess.TimeoutExpired: proc.kill();proc.wait()
serve()
'''

class Driver:
    def __init__(self, host, worker, tmp):
        self.host,self.worker,self.p=host,worker,tmp
        self.root=private(tmp/"state"); self.home=private(tmp/"home"); self.n=0

    def cli(self, fmt, *, label, verb="run", imp="fold", lose=False, pre=False, invalid=False, fail=False):
        self.n+=1; trace=self.p/f"wire-{self.n}"; shim=self.p/f"bridge-{self.n}"
        shim.write_text("#!"+str(Path(sys.executable).resolve())+"\n"+
            "worker="+repr(str(self.worker))+"\ntrace="+repr(str(trace))+"\nlose="+repr(lose)+"\ndrop_before="+repr(pre)+"\n"+SHIM);shim.chmod(0o700)
        cmd=[str(self.host),"--root",str(self.root),"--store-worker",str(shim)]
        if fmt is not None: cmd+=["--store-format",fmt]
        cmd += [verb,"--source","dual-fixture","--event","same"]
        if verb=="run": cmd += ["--implementation",imp,"--values="+("1000001" if invalid else "5,-4,10,0")]
        p=subprocess.Popen(cmd,cwd=self.home,env=dict(PATH=os.defpath,LANG="C",HOME=str(self.home),TMPDIR=str(self.home),XDG_STATE_HOME=str(self.home),XDG_CACHE_HOME=str(self.home),XDG_CONFIG_HOME=str(self.home),XDG_DATA_HOME=str(self.home)),start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try: out,err=p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=4);raise RuntimeError(label+": timeout")
        rows=[json.loads(x) for x in trace.read_text().splitlines()] if trace.exists() else []
        require(not any(r["t"]=="callback" for r in rows),label+": store-origin callback")
        require(not list(self.home.iterdir()),label+": output outside event store")
        if fail: require(p.returncode>0 and not out and err,label+": expected explicit failure, no receipt")
        else: require(p.returncode==0 and out and not err,label+": no clean successful response, diagnostics SHA "+sha(err))
        self.topology()
        return out,err,rows

    def topology(self):
        for x in self.root.rglob("*"):
            parts=x.relative_to(self.root).parts
            require(not x.is_symlink() and parts[0].startswith("aggregate-event-"), "unexpected artifact in root")
            require(len(parts)<2 or parts[1]=="record-store-v1","legacy store output")
            if x.is_dir(): require(len(parts)<=4,"unexpected directory")
            if x.is_file(): require((len(parts)==5 and parts[-1] in ("records.sqlite","records.sqlite-wal","records.sqlite-shm","records.jsonl")) or (len(parts)==4 and parts[-1].startswith(".") and parts[-1].endswith(".write.lock")), "unrecognised output file")
    def primary(self,fmt):
        files=list(self.root.rglob("records."+fmt));require(len(files)==1,"expected one primary");return files[0]
    def snap(self,fmt):
        f=self.primary(fmt)
        topology=[str(x.relative_to(self.root)) for x in sorted(self.root.rglob("*")) if not x.name.endswith(("-wal","-shm"))]
        fixed_files={str(p.relative_to(self.root)):filehash(p) for p in self.root.rglob("*") if p.is_file() and not p.name.endswith(("-wal","-shm"))}
        if fmt=="jsonl": return topology,fixed_files
        with closing(sqlite3.connect(f.as_uri()+"?mode=ro",uri=True)) as db:
            ident=db.execute("select scope,log_id,format,incarnation,head from record_store_identity").fetchall()
            rows=db.execute("select sequence,record_id,payload from journal order by sequence").fetchall()
        require(len(ident)==len(rows)==1 and ident[0][-1]==rows[0][0]==1,"unexpected sqlite rows/head")
        return topology,fixed_files,sha(repr((ident,rows)).encode())

def calls(rows): return [(r["mode"],r["m"]) for r in rows if r["t"]=="call"]
def checkread(rows,fmt):
    require(calls(rows)==[("open_existing","initialize"),("open_existing","accepted")],"read-only reconciliation missing")
    require(all(r["fmt"]==fmt+"-aggregate/v1" for r in rows if r["t"]=="call"),"wrong format in wire")
    require(any(r.get("s")=="verified_accepted" for r in rows),"missing verified read")

def main():
    ap=argparse.ArgumentParser()
    for n in ("host","host-sha","store","store-sha"):ap.add_argument("--"+n,required=True)
    ap.add_argument("--sqlite-control",action="store_true",help="old 05c bridge control only, no dual-store claim")
    a=ap.parse_args();host=Path(a.host).resolve(strict=True);worker=Path(a.store).resolve(strict=True)
    require(filehash(host)==a.host_sha and filehash(worker)==a.store_sha,"not the sealed pair")
    cases={}; store_outputs=[]; negatives=[]
    with tempfile.TemporaryDirectory(prefix="proteus-synthetic-dual-") as td:
        t=Path(td)
        for fmt in (["sqlite"] if a.sqlite_control else ["sqlite","jsonl"]):
            arg=None if fmt=="sqlite" else fmt
            d=Driver(host,worker,private(t/fmt)); tag=fmt+"-aggregate/v1"
            out,e,rr=d.cli(arg,label="invalid",invalid=True,fail=True)
            require(not rr and not list(d.root.iterdir()),"invalid input reached worker"); negatives.append(sha(e))
            # Lose only an actual worker ACK. Capture its receipt digest before dropping.
            out,_,rr=d.cli(arg,label="post-append",lose=True,imp=("fold" if fmt=="sqlite" else "sorted"))
            require(calls(rr)==[("create_new","initialize"),("create_new","append_accepted"),("open_existing","initialize"),("open_existing","accepted")],"not exactly one append then RO reconciliation")
            require(any(r.get("m")=="accepted" and r.get("s")=="verified_accepted" for r in rr),"no verified status after ACK drop")
            require(all(r["fmt"]==tag for r in rr if r["t"]=="call"),"wire init format")
            require(len(out.splitlines())==1,"more than one output")
            app=json.loads(out);receipt=app["receipt"]; typed=receipt["accepted"]
            require([r["h"] for r in rr if r["t"]=="lost"]==[sha(canonical(receipt))],"returned receipt does not match dropped ACK")
            require(receipt["sequence"]==1 and typed==dict(schema_version=1,contract="aggregate/v1",input_sha256=sha(b'{"values":[5,-4,10,0]}'),result=dict(count=4,min=-4,max=10,sum=11)),"typed result changed")
            require(app["source"]=="dual-fixture" and app["event"]=="same" and app["contract"]=="aggregate/v1","mis-bound event")
            snap=d.snap(fmt)
            explicit=None if a.sqlite_control else fmt
            reopened,_,rr=d.cli(explicit,label="cold show",verb="show");checkread(rr,fmt)
            require(reopened==out and d.snap(fmt)==snap,"cold reopen changed receipt/state")
            cases[fmt]={"wire_readonly_reconciliation":True,"typed_sha256":sha(canonical(typed)),"actual_lost_ack_sha256":sha(canonical(receipt)),"stdout_sha256":sha(out)}
            store_outputs.append(canonical(typed))
            if a.sqlite_control: continue
            other="sqlite" if fmt=="jsonl" else "jsonl"
            for verb in ("run","show"):
                _,_,rr=d.cli(other,label="foreign "+verb,verb=verb,fail=True)
                require(not any(m!="open_existing" or c not in ("initialize","accepted") for m,c in calls(rr)),"foreign reopened for write")
                require(all(r["fmt"]==other+"-aggregate/v1" for r in rr if r["t"]=="call"),"foreign format ignored")
                require(not any(r.get("s") in ("verified_absent","verified_accepted") for r in rr),"foreign accepted as valid")
                require(d.snap(fmt)==snap and not list(d.root.rglob("records."+other)),"foreign mutated event")
            check,_,rr=d.cli(fmt,label="correct after foreign",verb="show");checkread(rr,fmt);require(check==out,"original damaged by foreign")
            cases[fmt]["wrong_format_refused_both_commands"]=True
            if fmt=="jsonl":
                f=d.primary(fmt);raw=f.read_bytes();lines=raw.splitlines(keepends=True)
                require(len(lines)==2 and all(x.endswith(b"\n") for x in lines),"requires one sealed header and exactly one LF row")
                for fault,damaged in (("torn_suffix",raw+b'{"seq":'),("lost_committed_row",lines[0])):
                    # Only this disposable fixture mutates its own fresh, synthetic primary.
                    f.write_bytes(damaged);before=d.snap(fmt)
                    for verb in ("show","run"):
                        _,_,rr=d.cli(fmt,label=fault+"-"+verb,verb=verb,fail=True)
                        require(calls(rr) and all(m=="open_existing" and c in ("initialize","accepted") for m,c in calls(rr)),"damaged store not inspected readonly")
                        require(not any(r.get("s") in ("verified_accepted","verified_absent") for r in rr),"damaged store returned ordinary result")
                        require(any(r["t"]=="eof" or r.get("s")=="error" for r in rr),"no observable rejection at worker boundary")
                        require(d.snap(fmt)==before,"auto-repaired rejected primary")
                    f.write_bytes(raw)
                    check,_,rr=d.cli(fmt,label="primary restored",verb="show");checkread(rr,fmt);require(check==out,"restored primary did not verify")
                    cases[fmt][fault+"_refused_both_commands"]=True
                blank=Driver(host,worker,private(t/"empty-jsonl"))
                _,_,rr=blank.cli(fmt,label="exclude truly absent vs pending",pre=True,fail=True)
                require(sum(r["t"]=="not_forwarded" for r in rr)==1 and any(r.get("s")=="verified_absent" for r in rr),"missing genuinely empty baseline")
                emptyfile=blank.primary(fmt);header=emptyfile.read_bytes()
                require(len(header.splitlines(keepends=True))==1 and header.endswith(b"\n"),"empty primary is not a sealed empty header")
                emptyfile.write_bytes(header+b'{"seq":');before=blank.snap(fmt)
                _,_,rr=blank.cli(fmt,label="pending first append",verb="show",fail=True)
                require(calls(rr) and all(m=="open_existing" for m,c in calls(rr)) and not any(r.get("s") in ("verified_absent","verified_accepted") for r in rr) and any(r["t"]=="eof" or r.get("s")=="error" for r in rr),"unsealed first partial returned ordinary state")
                require(blank.snap(fmt)==before,"partial first append auto-repaired")
                cases[fmt]["true_empty_distinguished_from_partial_first_append"]=True
        require(len(set(negatives))==len(set(store_outputs))==1,"backend-specific admission error or typed output mismatch")
    require(filehash(host)==a.host_sha and filehash(worker)==a.store_sha,"inputs changed")
    print(json.dumps({"scope":"SQLite bridge control only" if a.sqlite_control else "cross-format synthetic lab","host_sha256":a.host_sha,"worker_sha256":a.store_sha,"cases":cases},sort_keys=True))
if __name__=="__main__": main()
