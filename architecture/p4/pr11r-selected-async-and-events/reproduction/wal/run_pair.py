#!/usr/bin/env python3
"""Pair one exact native Core fixture with one exact native Modules ELF.

All mutable files live in a fresh canonical 0700 scratch; old donors and
markers are available only to the independent parent-side verifier. Result
scope is an internal native selected-v3 fixture; not a stock HTTP release.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import signal
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import time

from lease_witness import LeaseWitness,canonical as lease_canonical,try_flock
from run_native_v3 import canonical,digest,exact,prepare,private,read_terminal,receipt
from sqlite_passive_snapshot import observe,sha,need

TARGET = "process_adapters::config::private_conversation_fixture::native_core_selected_conversation_uses_one_sdk_worker"
MARKER = "PROTEUS_PRIVATE_CONVERSATION_CORE_RESULT="
PREFIX = "PROTEUS_TEST_PRIVATE_CONVERSATION_"


def parent_pid(pid):
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("PPid:"):
            return int(line.split()[1])
    raise ValueError("kernel returned no parent PID")


def live_proc_tree(wrapper,owner):
    # A reaped thread creator can make per-thread children files lose a
    # process even while its thread-group's parent remains the exact Core.
    # The kernel PPid process relation is the independent authority.
    nodes={}
    for p in Path("/proc").iterdir():
        if not p.name.isdecimal():
            continue
        pid=int(p.name)
        try:
            nodes[pid]=parent_pid(pid)
        except (FileNotFoundError,ProcessLookupError,PermissionError):
            continue
    def ancestry(pid):
        seen=set()
        chain=[]
        while pid!=wrapper and (parent:=nodes.get(pid,0)):
            need(pid not in seen and len(chain)<20,"impossible process ancestry")
            seen.add(pid)
            chain.append(parent)
            pid=parent
        return chain if pid==wrapper else None
    need(owner in nodes,"kernel has no observable PPid for selected native lock owner")
    return {pid:chain for pid in nodes if (chain:=ancestry(pid)) is not None}


def secure_marker(path, *, max_bytes=4096):
    info=path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and
         info.st_uid==os.getuid() and not info.st_mode&0o077 and info.st_size<=max_bytes,
         "unsafe native rendezvous marker")
    return path.read_bytes()


def atomic_new(path,data=b""):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(data)


def command(core,worker,worker_sha,carrier,plan,proof):
    opts={
        "WORKER":"/native/proteus-session-storage-module",
        "WORKER_SHA256":worker_sha,
        "ROOT":"/carrier",
        "LAUNCH":"/inputs/launch.json",
        "LAUNCH_SHA256":sha(plan),
        "PROOF":"/proof",
    }
    argv=["/usr/bin/bwrap","--die-with-parent","--dev","/dev","--proc","/proc",
          "--ro-bind","/usr","/usr","--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64",
          "--symlink","usr/bin","/bin","--tmpfs","/tmp","--dir","/native","--dir","/inputs",
          "--ro-bind",str(core),"/native/core-libtest","--ro-bind",str(worker),opts["WORKER"],
          "--ro-bind",str(plan),opts["LAUNCH"],"--bind",str(carrier),"/carrier",
          "--bind",str(proof),"/proof","--chdir","/carrier","--clearenv","--setenv","PATH","/usr/bin",
          "--setenv","TMPDIR","/tmp","--setenv","HOME","/tmp","--setenv","RUST_BACKTRACE","0"]
    for key,value in opts.items(): argv.extend(("--setenv",PREFIX+key,value))
    return argv+["--","/native/core-libtest","--ignored","--exact",TARGET,"--nocapture"]


def stop(proc):
    if proc.poll() is not None:
        return proc.returncode
    os.killpg(proc.pid,signal.SIGTERM)
    try:
        return proc.wait(timeout=1)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL)
        return proc.wait(timeout=3)


def attach_live(wrapper,lease,core_sha,worker_sha):
    # Require the ELF holding the actual selected flock to be below the
    # exact native Core process in this bwrap launch's task tree. Both
    # identities verified from /proc, not fixture JSON or pid names.
    owner=lease.owned("after native Core selected generation started")
    paths=live_proc_tree(wrapper,owner)
    need(owner in paths,"filesystem owner not descended from paired launch")
    candidates=[]
    inspected={}
    for pid in paths:
        try:
            exe=Path(f"/proc/{pid}/exe")
            p=exe.stat()
            key=(p.st_dev,p.st_ino)
            d=inspected.get(key)
            if d is None:
                d=inspected[key]=sha(exe)
            if d in (worker_sha,core_sha):
                candidates.append((pid,d))
        except (FileNotFoundError,ProcessLookupError):
            continue
    core_pids=[p for p,h in candidates if h==core_sha]
    modules_pids=[p for p,h in candidates if h==worker_sha]
    need(len(core_pids)==1 and modules_pids==[owner] and core_pids[0] in paths[owner],
         "expected exactly one Core ELF ancestor and one exact child Modules ELF")
    return core_pids[0],owner


def raw_closed_fingerprints(db):
    parts={}
    for suffix in ("","-wal","-shm","-journal"):
        p=db.with_name(db.name+suffix)
        if p.exists() or p.is_symlink():
            info=lease_canonical(p,cap=4<<20)
            parts[suffix or "main"]=dict(bytes=info.st_size,sha256=sha(p))
    need(parts.get("main",{}).get("bytes",0)>0 and
         not parts.get("-journal",{}).get("bytes",0),
         "closed selected fixture outside SQLite WAL proof scope")
    return parts


def settled_lease_report(lease):
    lease.same()
    lease.sources_unchanged()
    need(lease.owner is None and len(lease.released_owners)==1 and
         lease.active_contender is None and try_flock(lease.fd),
         "paired native process not released")
    return dict(stable_existing_lock_inode=list(lease.raw_inode),exact_worker_sha256=lease.worker_sha256,
                phases=lease.samples,distinct_released_native_pids=lease.released_owners,
                donor_pins_unchanged=True,
                raw_database_after_writer_exit=raw_closed_fingerprints(lease.database))


def committed_image(case,live,raw):
    # Broker-managed process exit may leave a nonempty WAL. Read its committed
    # pages using SQLite on a distinct scratch COPY. The original post-exit
    # DB/WAL/SHM are never opened by SQLite or checkpointed in this QA step.
    # Always use a separate image, including SQLite DBs already checkpointed.
    id_dirs=(live.parent.parent.name,live.parent.name)
    replay=case/"wal-input-copy"
    target=case/"qa-read-only-snapshot"
    source_dir=replay.joinpath(*id_dirs);source_dir.mkdir(parents=True,mode=0o700)
    dest_dir=target.joinpath(*id_dirs);dest_dir.mkdir(parents=True,mode=0o700)
    for suffix in ("","-wal","-shm"):
        if (suffix or "main") in raw:
            source=live.with_name(live.name+suffix)
            destination=source_dir/source.name
            shutil.copyfile(source,destination)
            need(sha(destination)==raw[suffix or "main"]["sha256"],"WAL evidence snapshot copies differ")
    captured=source_dir/live.name
    sealed=dest_dir/live.name
    with closing(sqlite3.connect(captured.as_uri()+"?mode=ro",uri=True,timeout=1)) as read:
        read.execute("PRAGMA query_only=ON")
        read.execute("PRAGMA trusted_schema=OFF")
        need(read.execute("PRAGMA quick_check").fetchall()==[("ok",)],"committed WAL snapshot failed integrity")
        with closing(sqlite3.connect(sealed,timeout=1)) as dst:
            read.backup(dst,pages=32)
    need(raw_closed_fingerprints(live)==raw,"post-exit original main/WAL/SHM was modified by QA")
    return sealed


def run_native(a,case,root,old,launch,source,old_lock,old_lock_sha):
    cp=exact(a.core,a.core_sha)
    wp=exact(a.worker,a.worker_sha)
    need(cp!=wp and a.core_sha!=a.worker_sha and os.access(cp,os.X_OK) and os.access(wp,os.X_OK),
         "require two distinct executable real pinned ELFs")
    for p in (cp,wp):
        with p.open("rb") as f:need(f.read(4)==b"\x7fELF","not a native ELF")
    proof=case/"proof";proof.mkdir(mode=0o700)
    plan=case/"launch-plan.json";plan.chmod(0o400)
    stdout=case/"private-core.stdout"
    stderr=case/"private-core.stderr"
    keeper=LeaseWitness(root,old["scope"],old["log_id"],a.worker_sha,old["database_file_sha256"],
        source_pins={source:a.source_db_sha,old_lock:old_lock_sha,a.prior_native_receipt:a.prior_native_receipt_sha})
    with keeper as lease,stdout.open("xb") as output,stderr.open("xb") as errors:
        proc=subprocess.Popen(command(cp,wp,a.worker_sha,root,plan,proof),stdin=subprocess.DEVNULL,
                              stdout=output,stderr=errors,start_new_session=True)
        try:
            deadline=time.monotonic()+12
            while not (proof/"generation-ready").is_file() or (proof/"generation-ready.partial").exists():
                need(proc.poll() is None,"native Core failed/finished before actual verified generation barrier")
                need(time.monotonic()<deadline,"native Core generation barrier not reached")
                time.sleep(.005)
            ready=json.loads(secure_marker(proof/"generation-ready"))
            host_pid,worker_pid=attach_live(proc.pid,lease,a.core_sha,a.worker_sha)
            worker_generation=ready.get("worker_generation")
            need(type(worker_generation) is int and worker_generation>0 and host_pid!=worker_pid
                 and ready==dict(host_pid=host_pid,worker_pid=worker_pid,worker_generation=worker_generation,
                                 old_boundary=old["head"],mode="continue_existing"),
                 "native rendezvous disagrees with independent process and origin proof")
            atomic_new(proof/"qa-observed")
            need(proc.wait(timeout=14)==0,"native Core test exited nonzero (see private stdout/stderr)")
        finally:
            stop(proc)
        end=time.monotonic()+3
        while time.monotonic()<end:
            try:
                lease.released("same scoped inode available after both paired native processes exited")
                break
            except AssertionError:
                time.sleep(.01)
        else:
            lease.released("same scoped inode available after both paired native processes exited")
        witness=settled_lease_report(lease)
    need(stdout.stat().st_size<131072,"native Core witness stdout outside safe expected bounds")
    lines=[line[len(MARKER):] for line in stdout.read_text().splitlines() if line.startswith(MARKER)]
    need(len(lines)==1,"native result missing, duplicated or not exact ignored test marker")
    result=json.loads(lines[0])
    need(isinstance(result,dict),"native result is not an object")
    (case/"lease.json").write_text(json.dumps(witness,indent=2,sort_keys=True)+"\n")
    (case/"native.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    return result,witness


def verify(before,after,result,db,launch,*,worker_sha,launch_sha):
    need(after["head"]=={"session_seq":3,"history_revision":5} and
         len(after["ordered_attempts"])==3 and after["ordered_attempts"][:2]==before["ordered_attempts"],
         "old prefix changed or rejected calls wrote unexpected state")
    for key in ("scope","log_id","session_id","generation","base_history_revision","base_seal_sha256"):
        need(after[key]==before[key],"changed selected physical binding")
    tail=after["ordered_attempts"][-1]
    need(len(tail["facts"])==1,"not exactly one new durable fact")
    need(tail["expected"]==before["head"],"new owner from wrong durable prefix")
    x=result
    need(set(x)=={"binding","previous_terminal","cold_terminal","owner","fact_id","fact_record_sha256",
                 "opening_body_sha256","fact_body_sha256","terminal_body_sha256","predecessor","revision",
                 "private_worker_sha256","launch_sha256","same_worker_generation","physical_post_exit_oracle_required"},
         "native receipt unknown, missing or potentially raw fields")
    need(x["binding"]==launch["binding"] and x["private_worker_sha256"]==worker_sha and
         x["launch_sha256"]==launch_sha and x["predecessor"]==before["head"] and
         x["same_worker_generation"] is True and x["physical_post_exit_oracle_required"] is True,
         "native Core witness pins differ from launch and source")
    need(x["previous_terminal"]==launch["expected_head"]["receipt"] and
         x["cold_terminal"]==receipt(tail) and x["owner"]==tail["owner"] and
         x["fact_id"]==tail["facts"][0]["id"] and x["fact_record_sha256"]==tail["facts"][0]["record_sha256"],
         "actual Core-observed receipts did not match independently parsed physical rows")
    # Do not trust marker-provided hashes in lieu of known deterministic bytes.
    # Reconstruct each kind from the external test contract and the independently
    # sealed owner/previous head, leaving prior typed body vs wire envelope distinct.
    seed=dict(witness="pr11n-core-sdk-pair",owner=tail["owner"])
    opening=canonical(dict(seed,kind="opening",expected=before["head"])).encode("utf-8")
    fact=canonical(dict(seed,kind="fact",text="стойкий тест")).encode("utf-8")
    inner=dict(seed,kind="terminal",expected=before["head"])
    terminal=canonical(dict(body=inner,body_sha256=digest(canonical(inner).encode("utf-8"))))
    need(x["opening_body_sha256"]==digest(opening)==tail["opening"]["body_sha256"] and
         x["fact_body_sha256"]==digest(fact)==tail["facts"][0]["body_sha256"] and
         x["terminal_body_sha256"]==digest(terminal.encode("utf-8"))==tail["terminal"]["opaque_payload_sha256"] and
         x["revision"]==after["head"] and read_terminal(db,3)==terminal,
         "unexpected persisted body or forged output hash")
    return tail


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("source-db","prior-native-receipt","out","core","worker"):
        p.add_argument("--"+k,type=Path,required=k not in ("worker","core"))
    for k in ("source-db-sha","prior-native-receipt-sha","core-sha","worker-sha"):
        p.add_argument("--"+k,required=k not in ("core-sha","worker-sha"))
    p.add_argument("--prepare-only",action="store_true")
    a=p.parse_args()
    private(a.out)
    case=Path(tempfile.mkdtemp(prefix="prepare." if a.prepare_only else "pair.",dir=a.out))
    print(case,flush=True)
    source,old_lock,old_lock_sha,root,db,_lock,old,launch,_raw=prepare(a,case)
    if a.prepare_only:
        need(not any((a.core,a.core_sha,a.worker,a.worker_sha)),"prepare-only may not execute any binaries")
        print(json.dumps({"prepared":True,"native_executed":False,"launch_sha256":sha(case/"launch-plan.json"),
                          "database_sha256":sha(db),"closed_head":old["head"]},sort_keys=True))
        return
    need(a.core and a.core_sha and a.worker and a.worker_sha,"both exact pinned real binaries required")
    result,witness=run_native(a,case,root,old,launch,source,old_lock,old_lock_sha)
    original=witness["raw_database_after_writer_exit"]
    cold=committed_image(case,db,original)
    after=observe(cold)
    final=verify(old,after,result,cold,launch,worker_sha=a.worker_sha,launch_sha=sha(case/"launch-plan.json"))
    need(raw_closed_fingerprints(db)==original,"independent verification altered original stable DB/WAL bytes")
    need(sha(source)==a.source_db_sha and sha(old_lock)==old_lock_sha and
         sha(a.prior_native_receipt)==a.prior_native_receipt_sha and
         sha(a.core)==a.core_sha and sha(a.worker)==a.worker_sha,"original donor/executable pin changed")
    out=dict(core_sha256=a.core_sha,worker_sha256=a.worker_sha,
             native_core_specific_test=TARGET,one_exact_live_worker_below_actual_core_elf=True,
             writer_release_same_inode=True,no_legacy_source_mounted=True,shared_network_namespace=True,
             actual_test_only_selected_client=True,stock_daemon_or_ordinary_http_tested=False,
             first_two_physical_attempts_unchanged=True,donor_pins_unchanged=True,
             source_database_sha256=old["database_file_sha256"],closed_before=old["head"],closed_after=after["head"],
             new_attempt=final,physical_rows_after_sha256=after["canonical_physical_rows_sha256"],
             candidate_original_db_and_sidecars_unchanged_by_oracle=True,
             cold_snapshot_included_nonempty_wal=cold!=db,
             original_committed_wal_bytes=original.get("-wal",{}).get("bytes",0),
             native_receipt_sha256=sha(case/"native.json"))
    report=case/"success.json"
    report.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"pass":True,"success_sha256":sha(report),"closed_after":after["head"]},sort_keys=True))

if __name__=="__main__":
    main()
