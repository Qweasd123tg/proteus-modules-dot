#!/usr/bin/env python3
"""Synthetic aggregate/v1 witness: 05m built-in control or 05n pinned external pair."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import stat
import struct
import subprocess
import tempfile
import threading

EXPECTED={"count":4,"sum":11,"min":-4,"max":10}
VALUES="5,-4,10,0"
INPUT_DIGEST="dd721bd49cefea019e37a73f8fe14a51996bb435d171930cb8d9c042ab3c736a"
NAMES={"host":"proteus-local-aggregate","fold":"proteus-lab-aggregate-fold","sorted":"proteus-lab-aggregate-sorted"}

def need(check, message):
    if not check: raise RuntimeError(message)
def sha(path):
    with path.open("rb") as stream: return hashlib.file_digest(stream,"sha256").hexdigest()
def sha_bytes(value): return hashlib.sha256(value).hexdigest()
def mkdir(path):
    path.mkdir(mode=0o700)
    return path

class Opens:
    def __init__(self, paths):
        libc=ctypes.CDLL(None,use_errno=True)
        self.fd=libc.inotify_init1(os.O_NONBLOCK|os.O_CLOEXEC)
        need(self.fd>=0,"inotify unavailable")
        self.wds={}
        for folder in {p.parent for p in paths.values()}:
            wd=libc.inotify_add_watch(self.fd,os.fsencode(folder),0x20|0x10|0x01)
            need(wd>=0,"cannot watch synthetic executable directory")
            self.wds[wd]=folder
        self.paths={p:k for k,p in paths.items()}
    def drain(self):
        events=[]
        while True:
            try: packet=os.read(self.fd,65536)
            except BlockingIOError: return events
            at=0
            while at<len(packet):
                wd,mask,_,length=struct.unpack_from("iIII",packet,at)
                name=os.fsdecode(packet[at+16:at+16+length].split(b"\0",1)[0])
                at+=16+length
                need(wd in self.wds and not mask&0x4000,"inotify events lost")
                label=self.paths.get(self.wds[wd]/name)
                if label and mask&(0x20|0x10|0x01):
                    events.append((label,{0x20:"open",0x10:"close",0x01:"access"}[mask&(0x20|0x10|0x01)]))
    def close(self): os.close(self.fd)

def sample_linux_children(pid, executables, stop, sightings, digests):
    # Read minimal proc stat identity only; inspect exe only for descendants
    # in the newly created synthetic POSIX session. This works when a
    # sandbox does not expose the optional /proc/.../task/.../children file.
    known={}
    for label,p in executables.items():
        if p.exists():
            st=p.stat(); known[(st.st_dev,st.st_ino)]=label
    expected={k for k,p in executables.items() if k in ("fold","sorted") and p.exists()}
    verified=set()
    while not stop.is_set():
        try: processes=[x for x in Path("/proc").iterdir() if x.name.isdecimal() and int(x.name)>pid]
        except PermissionError: return
        for proc in processes:
            try:
                fields=(proc/"stat").read_text().rsplit(")",1)[1].split()
                if int(fields[3])!=pid: continue  # session id (field 6)
                exe=proc/"exe"; st=exe.stat()
                key=(st.st_dev,st.st_ino); label=known.get(key)
                if label:
                    sightings.add(label)
                else:
                    target=Path(os.readlink(exe))
                    for fixture in expected:
                        if target.name==NAMES[fixture] and target.is_relative_to("/tmp") and target.parent!=executables[fixture].parent:
                            sightings.add("staged_"+fixture)
                            if key not in verified:
                                digests.setdefault(fixture,set()).add(sha(exe))
                                verified.add(key)
            except (FileNotFoundError,ProcessLookupError,PermissionError): continue
        stop.wait(0.00005)

def call(paths,state,home,store_format,event,implementation=None):
    h=paths["host"]; store=paths["store"]
    cmd=[str(h),"--root",str(state),"--store-worker",str(store),
         "--store-format",store_format+"-execution-log","run" if implementation else "show",
         "--source","native-proof","--event",event]
    if implementation:
        cmd.extend(("--emit-admission","--implementation",implementation,"--values="+VALUES))
    context=mkdir(home/"context")
    profile_names=("HOME","TMPDIR","XDG_DATA_HOME","XDG_STATE_HOME","XDG_CACHE_HOME","XDG_CONFIG_HOME","XDG_RUNTIME_DIR")
    environment={k:str(mkdir(home/k.lower())) for k in profile_names}
    environment.update(PATH="/usr/bin:/bin",LANG="C",LC_ALL="C",TZ="UTC")
    scan=Opens(paths)
    observed=set(); digests={}; stop=threading.Event()
    sampler=None
    try:
        p=subprocess.Popen(cmd,env=environment,cwd=context,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE,start_new_session=True)
        sampler=threading.Thread(target=sample_linux_children,args=(p.pid,paths,stop,observed,digests))
        sampler.start()
        try: raw,err=p.communicate(timeout=12)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGTERM);p.communicate(timeout=4);raise
        events=scan.drain()
    finally:
        stop.set()
        if sampler is not None: sampler.join(timeout=2)
        scan.close()
    need(p.returncode==0 and not err and raw,f"native call failed ({p.returncode}): {err.decode(errors='replace')[:700]}")
    need(not any(f.is_file() or f.is_symlink() for f in home.rglob("*")),"unexpected artifacts outside durable state")
    lines=raw.splitlines()
    rows=list(map(json.loads,lines))
    result=rows[-1]; receipt=result["receipt"]; accepted=receipt["accepted"]
    typed=accepted["result"]
    need(result["contract"]==accepted["contract"]=="aggregate/v1" and result["source"]=="native-proof"
         and result["event"]==event and accepted["input_sha256"]==INPUT_DIGEST and accepted["schema_version"]==1
         and typed==EXPECTED and all(type(v) is int for v in typed.values()) and receipt["sequence"]==2,
         "unexpected typed aggregate receipt")
    need(rows[:-1] in ([{"kind":"admitted","execution_id":result["execution_id"]}],[]) and
         (implementation is not None or len(rows)==1),"bad early admission output")
    return result,p.pid,dict(opens=[l for l,m in events if m=="open"],
                             open_access_close=events,kernel_exe_samples=sorted(observed),
                             executed_staged_elf_digests={k:sorted(v) for k,v in sorted(digests.items())},
                             admission_notified=(len(rows)==2))

def dirs(root): return {p for p in root.iterdir() if p.is_dir()}
def format_rows(event,kind,work):
    [journal]=event.rglob("records."+kind)
    if kind=="sqlite":
        # Read only a detached copy; SQLite readers may create -wal/-shm.
        with tempfile.TemporaryDirectory(dir=work,prefix="inspect-") as d:
            root=Path(d)
            for n in ("records.sqlite","records.sqlite-wal","records.sqlite-journal"):
                if (journal.parent/n).exists(): shutil.copyfile(journal.parent/n,root/n)
            with sqlite3.connect((root/journal.name).as_uri()+"?mode=ro",uri=True) as db:
                need(db.execute("PRAGMA quick_check").fetchall()==[("ok",)],"SQLite quick_check failed")
                [(fmt,head,log,gen)]=db.execute("SELECT format,head,log_id,incarnation FROM record_store_identity")
                rows=[(s,op,json.loads(payload)) for s,op,payload in db.execute(
                    "SELECT sequence,record_id,payload FROM journal ORDER BY sequence")]
                need(fmt=="sqlite-execution-log/v1" and head==len(rows),"bad SQLite log metadata")
    else:
        raw=journal.read_bytes()
        first,*lines=raw.splitlines(keepends=True)
        hdr=json.loads(first)
        head,delim,seal=first.rpartition(b',"seal":')
        need(hdr["format"]=="jsonl-execution-log/v1" and int(hdr["head"],16)==len(lines)
             and int(hdr["end"],16)==len(raw) and raw.endswith(b"\n")
             and hdr["prefix"]==sha_bytes(b"".join(lines))
             and delim and hdr["seal"]==sha_bytes(head+b"}")
             and seal==json.dumps(hdr["seal"]).encode()+b"}\n","bad JSONL header/prefix seal")
        rows=[(r["seq"],r["id"],r["record"]) for r in map(json.loads,lines)]
        log,gen=hdr["log"],hdr["generation"]
    return journal,rows,log,gen

def verify_record(event,kind,work,algorithm,result):
    journal,rows,log,gen=format_rows(event,kind,work)
    need(log==event.name.removeprefix("aggregate-event-"),"inconsistent event namespace")
    need(len(rows)==2 and [r[0] for r in rows]==[1,2],"expected exactly one H1 and H2")
    r1,r2=[r[2] for r in rows]
    for seq,op,r in rows:
        need(r["schema"]=="ExecutionLog/v1" and r["log_id"]==log and r["generation"]==gen
             and r["execution_id"]==result["execution_id"] and r["operation_id"]==op and r["sequence"]==seq,
             "incorrect execution row identity")
    f1,f2=r1["fact"],r2["fact"]; out=result["receipt"]
    need(f1["type"]=="admitted" and f1["implementation"]==algorithm and f1["input_sha256"]==INPUT_DIGEST
         and f1["count"]==4 and f1["completion"]=={"record_id":r2["record_id"],"operation_id":r2["operation_id"]}
         and f2["type"]=="result_accepted" and f2["admission_record"]==r1["record_id"]
         and f2["candidate"]==out["accepted"] and r2["operation_id"]==out["operation_id"],"bad persisted selection")
    return rows

def snapshot(root):
    return {p:(p.stat().st_size,sha(p)) for p in root.rglob("*") if p.is_file()}

def check_expected_files(before,after,kind):
    changed={p for p in before.keys()|after.keys() if before.get(p)!=after.get(p)}
    for p in changed:
        need(kind=="sqlite" and (p.name.endswith(".sqlite-shm") or
             (p.name.endswith(".sqlite-wal") and all(s.get(p,(0,""))[0]==0 for s in (before,after)))),
             "unexpected durable change after read: "+p.name)
    return sorted({p.name for p in changed})

def case(source, pins, stage,kind,mode):
    package=mkdir(stage/"package"); root=mkdir(stage/"state")
    files={}
    for label in NAMES:
        if label=="host" or mode=="external":
            files[label]=package/NAMES[label]
            shutil.copyfile(source[label],files[label])
            files[label].chmod(0o500)
            need(sha(files[label])==pins[label],"bad synthetic executable copy")
    files["store"]=source["store"]
    phases={}; pids=set()
    def invoke(label,event,algorithm,compute):
        result,pid,trace=call(files,root,mkdir(stage/label),kind,event,algorithm)
        need(pid not in pids,"host PID reused in witness")
        pids.add(pid)
        opens=trace["opens"]
        need(opens.count("store")==1 and opens.count("host")==1+(compute and mode=="builtin")
             and (opens[:1]==["host"]),f"missing store or unexpected built-in host fallback {label}: {opens}")
        pair=[x for x in opens if x in ("fold","sorted")]
        if compute and mode=="external":
            need(pair==[algorithm] and "access" in [m for l,m in trace["open_access_close"] if l==algorithm],
                 f"expected only chosen installed ELF verification {label}: {trace}")
            other="sorted" if algorithm=="fold" else "fold"
            # A forked child may briefly inherit the host inode before an exec.
            # Do not equate such a sample to a host re-exec; the separate
            # inotify host open count above identifies any actual re-exec.
            need(not ({"fold","sorted","staged_"+other}&set(trace["kernel_exe_samples"])),
                 "wrong sampled worker or direct installed sibling exec")
            need(trace["executed_staged_elf_digests"].get(algorithm)==[pins[algorithm]],
                 f"did not observe matching staged worker executable via /proc: {label} {trace}")
        else:
            need(not pair and not ({"fold","sorted","staged_fold","staged_sorted"}&set(trace["kernel_exe_samples"])) and not trace["executed_staged_elf_digests"],"unexpected compute on re-open")
        need(trace["admission_notified"]==compute,"unexpected H1 notice count")
        phases[label]=trace
        return result

    a=invoke("new_fold","a","fold",True)
    [event_a]=dirs(root)
    records_a=verify_record(event_a,kind,stage,"fold",a)
    base_a=snapshot(event_a)
    need(invoke("old_a_other_selector","a","sorted",False)==a,"old event was recomputed")
    check_expected_files(base_a,snapshot(event_a),kind)
    b=invoke("new_sorted","b","sorted",True)
    [event_b]=dirs(root)-{event_a}
    records_b=verify_record(event_b,kind,stage,"sorted",b)
    need(a["receipt"]["accepted"]==b["receipt"]["accepted"] and a["execution_id"]!=b["execution_id"]
         and a["receipt"]["operation_id"]!=b["receipt"]["operation_id"],"typed parity/independent IDs failed")
    check_expected_files(base_a,snapshot(event_a),kind)
    before=snapshot(root)
    if mode=="external":
        disabled=mkdir(stage/"removed-fixtures")
        for label in ("fold","sorted"):
            files[label].rename(disabled/files[label].name)
        need(not files["fold"].exists() and not files["sorted"].exists()
             and sorted(p.name for p in package.iterdir())==[NAMES["host"]],"synthetic package still has worker")
    need(invoke("cold_show_a","a",None,False)==a and invoke("cold_show_b","b",None,False)==b,
         "cold show differs from committed receipts")
    need(verify_record(event_a,kind,stage,"fold",a)==records_a and
         verify_record(event_b,kind,stage,"sorted",b)==records_b,"cold read changed persisted rows")
    changed=check_expected_files(before,snapshot(root),kind)
    paths=snapshot(root)
    need(len(dirs(root))==2 and not (set(root.iterdir())-dirs(root)),"unexpected top-level state")
    allowed={"records."+kind,"records.sqlite-shm","records.sqlite-wal"}
    for p in paths:
        rel=p.relative_to(root)
        need(len(rel.parts) in (4,5) and rel.parts[0].startswith("aggregate-event-") and rel.parts[1]=="record-store-v1"
             and (p.name in allowed or re.fullmatch(r"\.[a-f0-9-]{36}\.write\.lock",p.name)), "unexpected state artifact")
    return dict(phases=phases,same_typed_result=EXPECTED,distinct_host_invocations=len(pids),
                result_rows=[len(records_a),len(records_b)],independent_execution_and_operation_ids=True,
                compute_binaries_absent_during_show=(mode=="external"),durable_data_files_unchanged=True,
                mutable_sqlite_sidecars_changed=changed,only_execution_log_files_in_state=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host",required=True,type=Path);p.add_argument("--store",required=True,type=Path)
    p.add_argument("--fold",type=Path);p.add_argument("--sorted",type=Path)
    for x in ("host","store","fold","sorted"): p.add_argument("--"+x+"-sha256")
    p.add_argument("--mode",required=True,choices=("builtin","external"))
    p.add_argument("--output",required=True,type=Path);p.add_argument("--scratch",required=True,type=Path)
    a=p.parse_args(); labels=["host","store"]+(["fold","sorted"] if a.mode=="external" else [])
    source={k:getattr(a,k).resolve(strict=True) for k in labels}
    pins={k:getattr(a,k+"_sha256") for k in labels}
    need(all(pins.values()) and len(set(pins.values()))==len(labels),"need independently sealed distinct executable SHA-256")
    for k,x in source.items():
        need(x.is_file() and stat.S_IMODE(x.stat().st_mode)&0o111 and sha(x)==pins[k],"source executable SHA/mode mismatch: "+k)
        with x.open("rb") as f: need(f.read(4)==b"\x7fELF","not a native ELF: "+k)
    stage=a.scratch.resolve(strict=True)
    need(shutil.disk_usage("/tmp").free>=562036736+2*1024**2 and shutil.disk_usage(stage).free>=2168455168,"not enough scratch to retain shared build floor")
    with tempfile.TemporaryDirectory(dir=stage,prefix="aggregate-dual-native-") as work:
        cases={k:case(source,pins,mkdir(Path(work)/k),k,a.mode) for k in ("sqlite","jsonl")}
    need(all(sha(source[k])==pins[k] for k in labels),"sealed inputs changed")
    with a.output.open("x") as f:
        json.dump(dict(mode=a.mode,inputs=pins,cases=cases,scope="private typed aggregate/v1 CLI only; no ABI, GUI, history, hot reload, failure injection or user data",measurement="inotify path events and Linux /proc child executable identity and staged-exec binary SHA-256; both H1/H2 read from physical state"),
                  f,sort_keys=True,indent=2); f.write("\n")
if __name__=="__main__": main()
