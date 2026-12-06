#!/usr/bin/env python3
"""Launch exact selected native HTTP test under a private filesystem mount."""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile
import time
import subprocess
import sys

from cold_oracle import check,load
from loopback_probe import must,json_digest
from probe import ALIAS
from lease_witness import canonical,exited,kernel_holds,stable,try_flock
from run_pair import live_proc_tree,stop
from sqlite_passive_snapshot import sha
from usage_oracle import derive,EXPORTS

HERE=Path(__file__).resolve().parent
W=HERE.parent
NEW_CASE="app_server::http::tests::migrated_text::socket::paired_process::ordinary_selected_listener_pages_history_after_two_async_turns"
REFERENCE="bcf0b16a2b63cc3c3649d9edb67bbca4940ff551437562013cd3d608c526545f"
OLD_RAW={
"jsonl": [
  "b64f4c61597752eb3b85540044a48eb001e241e9ae4730bdd98065ca103c7b4c",
  "e97b5d8869be0c9a4f99fe6b0a0bc225e05c7213518c06ca25de6abd7831579a",
  "de2d92bc8b268b0aea91fc54669e2badb5e98821e50562b2b27795b8827a9776",
  "f74cabdbf39cece0a7b5fa845bedb72d0cf54e75f3ae088bbf2cecc0a229ce41",
  "859a64620e8765d996bfe6ce67246a9c8a29b42818b0518b3bc8f5fff6ddab3a",
],
"sqlite": [
  "9a94e054ce7684f5c181af7fb4c5b64f82820d73c17eb02a5d8e9525ff55b118",
  "f4beab7f5cdffaffa4ad6e6658555e6434cd81e17adb539cbc8a57c483cabf57",
  "592e541024c9dc170217dcc4eead6ecc9b1aeb4b38e1e5a50595abf3b64b90dd",
  "6e52865e76026c14332cc5e651618141300fbc1279f33df7b9ed16ce82ae317a",
  "b107399a8a2dc9e961f452e8f5b152d4b2c889688b21c52d71e93cc895501d08",
]}


def pinned(p,h,cap=128<<20):
    info=canonical(p,cap=cap)
    must(info.st_size and sha(p)==h,"stale native/donor pin: "+p.name)
    return p


def pair_argv(a,ds,artifact,birth,deps):
    cmd=["/usr/bin/bwrap","--die-with-parent","--dev","/dev","--proc","/proc","--ro-bind","/usr","/usr",
         "--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
         "--ro-bind",str(a.core),"/runner/core-libtest","--ro-bind",str(a.worker),"/runner/modules-worker",
         "--ro-bind",str(a.reference),"/runner/reference-worker",
         "--ro-bind",str(ds),"/runner/trusted-descriptor.json","--bind",str(artifact),"/artifacts",
         "--tmpfs","/tmp","--chdir","/artifacts","--clearenv"]
    env={"PATH":"/usr/bin","HOME":"/artifacts","TMPDIR":"/tmp","RUST_BACKTRACE":"0",
         "PROTEUS_TEST_REFERENCE_MODULE":"/runner/reference-worker",
         "PROTEUS_TEST_SESSION_STORAGE_MODULE":"/unavailable/old-worker",
         "PROTEUS_TEST_MIGRATED_TEXT_DESCRIPTOR":"/runner/trusted-descriptor.json",
         "PROTEUS_TEST_MIGRATED_TEXT_ARTIFACT_DIR":"/artifacts",
         "PROTEUS_TEST_MIGRATED_TEXT_SEED_SHA256":birth["canonical_seed_sha256"],
         "PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER":"/runner/modules-worker",
         "PROTEUS_TEST_PRIVATE_CONVERSATION_WORKER_SHA256":a.worker_sha}
    for key,value in env.items(): cmd+=["--setenv",key,value]
    for path in (deps["marker"],deps["verifier"],deps["stage"].parent):
        cmd+=["--ro-bind",str(path),str(path)]
    return cmd+["--","/runner/core-libtest","--ignored","--exact",NEW_CASE,"--test-threads=1","--nocapture"]


def wait_ready(root,proc):
    ready=root/"ready.json"
    end=time.monotonic()+12
    while not ready.is_file() or (root/"ready.partial").exists():
        must(proc.poll() is None and time.monotonic()<end,"native selected socket did not become ready; inspect private log")
        time.sleep(.015)
    # Fixture creates the random token with umask 077; never print it.
    r=canonical(ready,cap=16384)
    must(not r.st_mode&0o077,"unsafe ready token file mode")
    return ready


def lease_owned(lock,fd,wrapper,core_sha,worker_sha):
    linode=stable(canonical(lock,cap=64))
    must(linode==stable(os.fstat(fd)),"stable lease inode replaced")
    m=re.fullmatch(rb"pid=([1-9][0-9]*)\n",os.pread(fd,64,0))
    must(m,"native writer PID diagnostic absent")
    pid=int(m[1]); pidfd=os.pidfd_open(pid)
    try:
        pproc=Path("/proc")/str(pid)/"exe"
        must(not exited(pidfd) and sha(pproc)==worker_sha and kernel_holds(pid,linode) and not try_flock(fd),
             "actual exact selected worker does not hold same exclusive flock")
        tree=live_proc_tree(wrapper,pid)
        must(pid in tree and any(sha(Path("/proc")/str(p)/"exe")==core_sha for p in tree[pid]),
             "bound writer is not a genuine descendant of exact listening Core")
        return pidfd
    except BaseException:
        os.close(pidfd)
        raise


def one(a,cohort):
    source=a.donor/cohort
    dh,stagh,recph,seedh,birthh=OLD_RAW[cohort]
    ds=pinned(source/"descriptor.json",dh,4096)
    seed_p=pinned(source/"canonical-seed.stock-witness.json",seedh,65536)
    birth_p=pinned(source/"verified-birth.stock-witness.json",birthh,65536)
    stock_export=pinned(source/"ordered-export.json",EXPORTS[cohort])
    seed=load(seed_p);birth=load(birth_p)
    usage_expected=derive(load(stock_export,max_size=512<<10),seed)
    d=load(ds)
    must(set(d)=={"marker","marker_sha256","stage","receipt","verifier","verifier_sha256"},
         "unexpected trusted donor descriptor shape")
    deps={k:Path(d[k]) for k in ("marker","stage","receipt","verifier")}
    expected={ds:dh,seed_p:seedh,birth_p:birthh,stock_export:EXPORTS[cohort],deps["marker"]:d["marker_sha256"],deps["verifier"]:d["verifier_sha256"],
              deps["stage"]:stagh,deps["receipt"]:recph,a.core:a.core_sha,a.worker:a.worker_sha,a.reference:REFERENCE}
    for path,h in expected.items():pinned(path,h)
    stage=deps["stage"].parent
    must(stage==deps["receipt"].parent and {p.name for p in stage.iterdir()}=={deps["stage"].name,deps["receipt"].name},
         "cannot mount auxiliary source files")
    case=Path(tempfile.mkdtemp(prefix=cohort+"-",dir=a.out))
    print(case,flush=True)
    artifact=case/"artifacts";artifact.mkdir(mode=0o700)
    flog=case/"private-native.log"
    cl=case/"sanitized-client.log"
    db=artifact/"destination"/birth["scope"]/birth["log_id"]/"conversation.sqlite"
    lock=db.parent.parent/f".{birth['log_id']}.write.lock"
    fd=None;pidfd=None;inner=None
    with flog.open("xb") as out:
        proc=subprocess.Popen(pair_argv(a,ds,artifact,birth,deps),stdin=subprocess.DEVNULL,stdout=out,stderr=out,start_new_session=True)
        try:
            ready=wait_ready(artifact,proc)
            must(lock.is_file(),"selected listener was ready before its sole writable slot was owned")
            fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
            pidfd=lease_owned(lock,fd,proc.pid,a.core_sha,a.worker_sha)
            with cl.open("xb") as http:
                command=[sys.executable,"-B",str(HERE/"probe.py"),"--ready",str(ready),"--out",str(artifact/"client-done"),
                         "--session-id",birth["session_id"],"--seed-messages-sha256",json_digest(seed["conversation"]["messages"]),
                         "--alias",ALIAS,"--phase",a.phase,"--wrong-read-status",str(a.wrong_read_status),
                         "--wrong-send-status",str(a.wrong_send_status)]
                inner=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=http,stderr=http,start_new_session=True)
                must(inner.wait(timeout=16)==0,"independent TCP oracle failed; inspect sanitized client log")
            must(proc.wait(timeout=12)==0,"selected native listener test failed; inspect private log")
        finally:
            if inner is not None:stop(inner)
            stop(proc)
        if pidfd is not None:
            expiry=time.monotonic()+3
            while not exited(pidfd):
                must(time.monotonic()<expiry,"native selected background process did not exit")
                time.sleep(.01)
            must(stable(canonical(lock,cap=64))==stable(os.fstat(fd)) and try_flock(fd),
                 "selected lock inode replaced or unreleased")
        must("1 passed; 0 failed" in flog.read_text(),"native run did not execute exact listener test")
        native=load(artifact/"paired-http-receipt.json");client=load(artifact/"client-done")
        cold=check(case,db,seed,birth,native,client,usage_expected,fd)
        events=load(artifact/"selected-async-events.json")
        must(events==dict(format="pr11r-selected-async-events/v1",session_dir=ALIAS,
                          revisions=[2,3,4],run_ids=["pr11r-async-first","pr11r-async-second"],terminal_revisions=[3,4])
             and json_digest(events)==client["events_receipt_sha256"]==native["selected_async_events_sha256"],
             "independent events receipt and native view disagree")
        paged_file=artifact/"selected-paged-history.json"
        pages=load(paged_file)
        must(set(pages)=={"format","session_dir","revisions","totals","tail_sha256_by_revision","preceding_sha256_by_revision"}
             and pages["format"]=="pr11s-selected-paged-history/v1" and pages["session_dir"]==ALIAS
             and pages["revisions"]==[2,3,4] and pages["totals"]==[2,4,6]
             and pages["tail_sha256_by_revision"]==client["display_history_sha256_by_revision"]
             and len(set(pages["preceding_sha256_by_revision"]))==3
             and all(re.fullmatch(r"[0-9a-f]{64}",v) for v in pages["preceding_sha256_by_revision"])
             and json_digest(pages)==client["paged_receipt_sha256"]==native["selected_paged_history_sha256"],
             "independent paged receipt, full transcript and native view disagree")
    if pidfd is not None:os.close(pidfd)
    if fd is not None:os.close(fd)
    must(all(sha(p)==h for p,h in expected.items()),"original legacy/stage/binary pin changed")
    output=dict(**cold,cohort=cohort+"-origin",core_sha256=a.core_sha,worker_sha256=a.worker_sha,
                genuine_selected_worker_flock_seen_and_released=pidfd is not None,
                client_receipt_sha256=sha(artifact/"client-done"),native_receipt_sha256=sha(artifact/"paired-http-receipt.json"),
                stock_ordinary_http_daemon_tested=False,original_sources_unchanged=True,
                old_source_worker_unmounted=True,selected_async_witness=events,selected_async_canonical_sha256=json_digest(events),
                selected_async_file_sha256=sha(artifact/"selected-async-events.json"),wire=client["wire"],paging=client["paging"],selected_cursor=client["selected_cursor"],
                paged_native_and_client_views_matched=True,selected_paged_file_sha256=sha(paged_file),
                selected_paged_canonical_sha256=json_digest(pages))
    p=case/"success.json"
    p.write_text(json.dumps(output,indent=2,sort_keys=True)+"\n")
    print(sha(p),flush=True)


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("core","worker","reference","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--core-sha",required=True)
    p.add_argument("--worker-sha",required=True)
    p.add_argument("--donor",type=Path,required=True)
    p.add_argument("--phase",default="two-turn")
    p.add_argument("--wrong-read-status",type=int,choices=(400,404),default=400)
    p.add_argument("--wrong-send-status",type=int,choices=(200,400,404),default=200)
    p.add_argument("--cohort",choices=("jsonl","sqlite","both"),default="both")
    a=p.parse_args()
    must(a.out==a.out.resolve(strict=True) and not a.out.stat().st_mode&0o077,"unsafe private output dir")
    for cohort in ("jsonl","sqlite") if a.cohort=="both" else (a.cohort,):
        one(a,cohort)

if __name__=="__main__":
    main()
