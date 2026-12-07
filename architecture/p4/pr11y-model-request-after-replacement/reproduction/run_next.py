#!/usr/bin/env python3
"""PR11y: one deterministic synthetic turn against a disposable clone of each verified checkpoint."""
import argparse
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from cold_oracle import load
from compare_reopen import compare_reopen
from lease_witness import canonical, exited, stable, try_flock
from loopback_probe import must
from run_listener import lease_owned
from run_pair import atomic_new, committed_image, raw_closed_fingerprints, secure_marker, stop
from run_reopen import CASE as OLD_CASE, ORACLE_SHA, REOPEN_ORACLE_SHA, native_argv as readonly_argv
from run_replacement import WORKER_SHA, dump, inputs
from sqlite_passive_snapshot import sha
from verify_committed_http_db import uid
from verify_restart_chain import snapshot
from verify_selected_replacement import verify

CASE = ("app_server::http::tests::migrated_text::socket::paired_process::replace_continue::"
        "provider_receives_only_verified_replacement_on_next_turn")
RECEIPT = "replacement-next-turn.json"
NEXT_ORACLE_SHA = "35c8881350009a163683886c2dc2be31d74b7725085c8ac33a4aa481c1790832"
CAPTURE = "replacement-next-turn-capture.json"
READY, RELEASE = "replacement-next-ready", "replacement-next-release"
HEX = re.compile(r"[0-9a-f]{64}\Z")
COHORTS = ("jsonl", "sqlite")


def anchors(a):
    for p,h in ((a.predecessor/"index.json",a.predecessor_sha),(a.origin/"index.json",a.origin_sha)):
        canonical(p,cap=65536)
        must(sha(p) == h, "incorrect exact evidence root")
    x,w=load(a.predecessor/"index.json"),load(a.origin/"index.json")
    must(x["format"]=="pr11x-paired-fresh-core-reopen/v1" and
         w["format"]=="pr11w-paired-orderly-replacement/v1" and
         x["prior_pr11w_manifest_sha256"] == a.origin_sha and
         w["native_modules_worker_sha256"] == WORKER_SHA and
         all(m["core_sha256"] != a.core_sha and m["installed_application_tested"] is False for m in (w,x)) and
         all([r["cohort"] for r in m["results"]] == list(COHORTS) for m in (w,x)),
         "not the exact ordered two-cohort closed evidence graph")
    return zip(w["results"],x["results"])


def find_case(root, expected):
    choices=[p for p in root.iterdir() if p.name.startswith(expected["cohort"]+"-")]
    must(len(choices)==1, "not one unique prior cohort")
    case=choices[0]
    canonical(case,directory=True)
    must(load(case/"result.json")==expected, "old run result differs from its pinned index")
    return case


def clone(p, dst, digest, mode):
    canonical(p,cap=256<<10)
    dst.parent.mkdir(parents=True,mode=0o700)
    with p.open("rb") as f,dst.open("xb") as out:
        shutil.copyfileobj(f,out)
    dst.chmod(mode)
    must(stable(dst.stat()) != stable(p.stat()) and sha(dst)==sha(p)==digest and
         list(dst.parent.iterdir())==[dst], "not an independent exact contained database clone")


def native_argv(a, desc, deps, birth, case, ro, writable, db_sha, opened_id):
    base=readonly_argv(a,desc,deps,birth,case,ro,db_sha,opened_id)
    end=base.index("--")
    cmd=base[:end]
    root_env=cmd.index("PROTEUS_TEST_MIGRATED_TEXT_REPLACEMENT_ROOT")
    must(cmd[root_env-1]=="--setenv" and cmd[root_env+1]=="/runner/committed" and
         base[-3]==OLD_CASE, "prior scoped argv shape changed")
    cmd[root_env+1]="/runner/next-writable"
    cmd.extend(["--bind",str(writable),"/runner/next-writable",
                "--ro-bind",str(a.worker),"/runner/modules-worker",
                "--setenv","PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER","/runner/modules-worker",
                "--setenv","PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER_SHA256",WORKER_SHA])
    child=base[end:]
    child[-3]=CASE
    return cmd+child


def verify_x(a, w, x):
    c=x["cohort"]
    wx=find_case(a.origin,w); xx=find_case(a.predecessor,x)
    must(x["native_test_count"]==1 and all(x[k] is True for k in
         ("exact_physical_rows_unchanged_between_images","independent_fresh_libtest_process",
          "modules_writer_not_mounted_or_configured","original_image_and_sidecars_unchanged",
          "readonly_checkpoint_mount","same_independent_sql_proof")) and
         x["readonly_image_journal_mode"]=="delete" and
         w["source_unchanged"] is True and w["original_image_and_sidecars_unchanged"] is True and
         w["closed_wal_bytes"]==x["prior_closed_wal_bytes"],
         "predecessor not the successful PR11x read-only experiment")
    desc,deps,pins,birth,seed,base=inputs(a,c)
    slot=Path(birth["scope"])/birth["log_id"]/"conversation.sqlite"
    p_w=wx/"qa-read-only-snapshot"/slot
    p_x=xx/"readonly-cold"/slot
    mount_sha=x["mounted_read_image_sha256"]
    prior_sha=w["sql"]["independent_checkpointed_image_sha256"]
    must(x["input_checkpoint_sha256"]==prior_sha, "PR11x base differs from positive PR11w")
    rows=seed["conversation"]["messages"]
    pin_files={
       a.origin/"index.json":a.origin_sha, a.predecessor/"index.json":a.predecessor_sha,
       p_w:prior_sha, p_x:mount_sha, xx/"artifacts/fresh-replacement-core.json":x["fresh_native_receipt_sha256"],
       wx/"expected-before.json":w["input_expectations_sha256"],
       wx/"result.json":sha(wx/"result.json"), xx/"result.json":sha(xx/"result.json")
    }
    for p,h in pin_files.items():
        canonical(p,cap=256<<10)
        must(sha(p)==h, "pinned prior file changed")
    for p,h in ((p_w,prior_sha),(p_x,mount_sha)):
        must(raw_closed_fingerprints(p)=={"main":dict(sha256=h,bytes=p.stat().st_size)},
             "uncheckpointed or replaced old evidence input")
    prior=verify(p_w, rows, dict(base,db_sha256=prior_sha))
    expect=dict(base,db_sha256=mount_sha)
    must(prior==w["sql"] and load(wx/"expected-before.json")==base and
         verify(p_x,rows,expect)==dict(prior,independent_checkpointed_image_sha256=mount_sha) and
         snapshot(p_w)[1:]==snapshot(p_x)[1:],
         "PR11x is not the exact physical replacement")
    r_cold=dict(prior,independent_checkpointed_image_sha256=mount_sha)
    must(compare_reopen(p_x,seed,expect,r_cold,xx/"artifacts/fresh-replacement-core.json")==x["comparison"],
         "prior real fresh Core receipt did not independently verify")
    previous=snapshot(p_x)
    [open_rec]=previous[2]; opened_id=open_rec[1]; uid(opened_id)
    return desc,deps,{**pin_files,**pins},birth,seed,slot,p_x,expect,r_cold,previous,opened_id


def one(a,w,x,compare_next):
    desc,deps,pins,birth,seed,slot,prior,expect,cold_receipt,previous,opened_id=verify_x(a,w,x)
    c=x["cohort"]; digest=expect["db_sha256"]
    if a.preflight_only:
        print(c,"prior W/X proof and exact untouched input verified; native next-turn not run")
        return None
    case=Path(tempfile.mkdtemp(prefix=c+"-",dir=a.out))
    art=case/"artifacts"; art.mkdir(mode=0o700)
    ro=case/"readonly"; copied_ro=ro/slot
    rw=case/"next-writable"; db=rw/slot
    clone(prior,copied_ro,digest,0o400)
    clone(prior,db,digest,0o600)
    pins[copied_ro]=digest
    before=raw_closed_fingerprints(prior)
    must(raw_closed_fingerprints(db)==before==raw_closed_fingerprints(copied_ro),
         "physical clone differs before native launch")
    cmd=native_argv(a,desc,deps,birth,case,ro,rw,digest,opened_id)
    lock=db.parent.parent/f".{birth['log_id']}.write.lock"
    atomic_new(lock)
    lock_inode=stable(canonical(lock,cap=64))
    log=case/"private-native.log"
    with ExitStack() as stack:
        output=stack.enter_context(log.open("xb"))
        proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=output,stderr=output,start_new_session=True)
        stack.callback(stop,proc)
        ready=art/READY
        end=time.monotonic()+12
        while not ready.is_file() or not ready.stat().st_size:
            must(proc.poll() is None and time.monotonic()<end,"selected next turn did not settle; private log has detail")
            time.sleep(.01)
        must(secure_marker(ready)==b"ready\n", "unexpected next-turn marker")
        fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        stack.callback(os.close,fd)
        must(stable(os.fstat(fd))==lock_inode, "independent synthetic lease inode changed before proof")
        pidfd=lease_owned(lock,fd,proc.pid,a.core_sha,a.worker_sha)
        stack.callback(os.close,pidfd)
        atomic_new(art/RELEASE,b"release\n")
        must(proc.wait(timeout=16)==0,"native next-turn test failed during orderly closure")
        expire=time.monotonic()+3
        while not exited(pidfd):
            must(time.monotonic()<expire,"selected real storage worker still running")
            time.sleep(.01)
        must(stable(canonical(lock,cap=64))==stable(os.fstat(fd)) and try_flock(fd),"unstable or unreleased writer lease")
        must("1 passed; 0 failed" in log.read_text() and CASE in log.read_text(),"expected exactly one real next-turn libtest")
        proof_path=art/RECEIPT
        capture=art/CAPTURE
        canonical(proof_path,cap=4096)
        canonical(capture,cap=65536)
        must({p.name for p in art.iterdir()}=={RECEIPT,CAPTURE,READY,RELEASE},"unexpected writable artifact")
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            raw=raw_closed_fingerprints(db)
            after=committed_image(case,db,raw)
            _,head,ops,terms,facts=snapshot(after)
            _,old_head,old_ops,old_terms,old_facts=previous
            must(head[:-2]==old_head[:-2] and head[-2:]==(2,4) and len(ops)==len(terms)==2 and
                 ops[:1]==old_ops and terms[:1]==old_terms and not old_facts and all(f[1]==1 for f in facts),
                 "next-turn append changed a historical V2 physical frame or did not advance exactly once")
            comparison=compare_next(copied_ro,seed,expect,cold_receipt,after,proof_path,capture)
            must(raw_closed_fingerprints(db)==raw,"independent verification touched original post-close image")
        finally:
            fcntl.flock(fd,fcntl.LOCK_UN)
    must(all(sha(p)==h for p,h in pins.items()) and
         raw_closed_fingerprints(prior)==before==raw_closed_fingerprints(copied_ro),
         "immutable prior, mounted pristine copy or sidecars changed")
    result=dict(cohort=c,native_test_count=1,disposable_clone_only=True,closed_wal_bytes=raw.get("-wal",{}).get("bytes",0),
        predecessor_physical_v2_frame_unchanged=True,old_readonly_checkpoint_unchanged=True,
        real_modules_lease_seen_and_released=True,committed_attempts_added=1,
        source_snapshot_sha256=digest,independent_post_close_snapshot_sha256=sha(after),
        native_receipt_sha256=sha(proof_path),private_capture_sha256=sha(capture),comparison=comparison)
    dump(case/"result.json",result)
    return result


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("core","worker","reference","donor","predecessor","origin","out"):
        p.add_argument("--"+k,type=Path,required=True)
    for k in ("core","predecessor","origin"):
        p.add_argument("--"+k+"-sha",required=True)
    p.add_argument("--preflight-only",action="store_true")
    a=p.parse_args()
    a.worker_sha=WORKER_SHA
    must(all(HEX.fullmatch(h) for h in (a.core_sha,a.predecessor_sha,a.origin_sha)),"explicit full SHA pins required")
    for d in (a.predecessor,a.origin,a.out):
        canonical(d,directory=True)
    must(a.out.stat().st_uid==os.getuid() and not a.out.stat().st_mode&0o077 and not list(a.out.iterdir()),
         "require empty private output directory")
    for module,h in (("verify_selected_replacement",ORACLE_SHA),("compare_reopen",REOPEN_ORACLE_SHA)):
        must(sha(Path(sys.modules[module].__file__).resolve())==h,"unexpected inherited oracle")
    compare=None
    if not a.preflight_only:
        from compare_next import compare_next
        must(sha(Path(sys.modules["compare_next"].__file__).resolve())==NEXT_ORACLE_SHA, "unexpected next-turn oracle")
        compare=compare_next
    results=[one(a,w,x,compare) for w,x in anchors(a)]
    if not a.preflight_only:
        dump(a.out/"index.json",dict(format="pr11y-paired-synthetic-next-turn/v1",core_sha256=a.core_sha,
             predecessor_sha256=a.predecessor_sha,origin_sha256=a.origin_sha,results=results,
             real_provider_or_user_session_tested=False,installed_desktop_tested=False))
        print("index.json",sha(a.out/"index.json"))


if __name__=="__main__":
    main()
