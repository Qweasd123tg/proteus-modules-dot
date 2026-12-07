"""E2d45 Linux witness: authenticated real workflow turn and post-exit physical read."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import tempfile

PREVIOUS = "cf2b21d56383845f6ac5d37590d6622e7bfb4a578237593501868c9f7a27402c"
FIRST = "e2d44_first_named_sdk_turn_over_exact_protected_http"

def pinned_previous(path):
    import hashlib
    with path.open("rb") as f:
        assert hashlib.file_digest(f,"sha256").hexdigest() == PREVIOUS
    spec=importlib.util.spec_from_file_location("sealed_genesis",path)
    assert spec and spec.loader
    g=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    return g

def decode_report(log, prefix):
    raw,=re.findall(re.escape(prefix)+r"=(\{[^\n]+\})",log)
    return json.loads(raw)

def check_first_end(p, out, app, boot, report, binding, before):
    done=p.record(out,"result.json")
    worker=done["worker_pid"]
    reader=done["reader_pid"]
    assert len({app,worker,reader})==3
    assert report["worker_pid"]==boot["worker_pid"]==worker
    assert report["reader_pid"]==reader
    assert report["legacy_calls"]==0 and report["generation"]==1
    assert done["facts"]==report["facts"]==5
    assert boot["launch"]["binding"]==binding
    assert boot["seed"]["seed"]["conversation"]["messages"]==before
    assert done["history"][:len(before)]==before
    assert len(done["history"])==done["messages"]==report["messages"]==4
    terminal=done["terminal"]["receipt"]
    assert terminal["predecessor"]=={"session_seq":0,"history_revision":2}
    assert terminal["current"]==done["revision"]==report["revision"]=={
        "session_seq":1,"history_revision":3}
    p.reaped(app,worker,reader)
    return done

def post_exit_read(d,p,sdk,temp,pin,init,request,rows,revision,existing_pids):
    # The child gets no expected rows, terminal, lease, or writer descriptor.
    scratch=p.mk(temp,"post-exit-reader")
    name=("service::handoff::audit::tests::e2d4_anchor::fresh_reader"
          "::read_scoped_text_in_fresh_process")
    cmd=[str(sdk),"--exact",name,"--ignored","--test-threads=1","--nocapture"]
    env=dict(PATH="/usr/bin:/bin",HOME=str(scratch),TMPDIR=str(scratch),
             PROTEUS_TEST_E2D18_FRESH_READER="1",PROTEUS_E2D38_PROFILE_PIN=pin,
             PROTEUS_TEST_E2D45_POST_EXIT_READER="1")
    payload=json.dumps([init,request],separators=(",",":"),ensure_ascii=False).encode()
    assert 0<len(payload)<=64<<10
    with subprocess.Popen(cmd,cwd=scratch,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,start_new_session=True) as child:
        pid=child.pid
        try:
            stdout,stderr=child.communicate(input=payload,timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(pid,signal.SIGKILL)
            child.communicate()
            raise
        failures=stderr.decode("utf-8")
        assert child.returncode==0,failures
        assert stdout.count(b"1 passed; 0 failed")==1
    d.reap_descendants()
    p.reaped(pid)
    assert pid not in existing_pids
    report=decode_report(failures,"E2D45_POST_EXIT_V1")
    assert report==dict(pid=pid,session_id=request["expected_session_id"],revision=revision,rows=rows)
    return pid

def scenario(g,d,p,root,donor,bins,sdk_sha):
    core,sdk,reference,legacy=bins
    home=p.mk(root,"home")
    temp=p.mk(root,"temp")
    custody=p.mk(temp,"custody")
    p.mk(custody,d.SUBDIR)
    d.files(custody,False)
    env=dict(PATH="/usr/bin:/bin",HOME=str(home),TMPDIR=str(temp),
             PROTEUS_TEST_E2D4_BACKEND=donor,
             PROTEUS_TEST_REFERENCE_MODULE=str(reference),
             PROTEUS_TEST_SESSION_STORAGE_MODULE=str(legacy))
    pin_pid,log=g.run(d,p,core,g.BASE+"e2d44_socket_profile_pin",root,env)
    pin,=re.findall(r"E2D44_PROFILE_PIN=([0-9a-f]{64})\b",log)
    profile,=re.findall(r"E2D44_PROFILE_JSON=(\{[^\n]+\})",log)
    assert len(profile.encode("utf-8"))<=64<<10 and isinstance(json.loads(profile),dict)
    env["PROTEUS_E2D30_CUSTODY"]=str(custody)
    pub=p.mk(root,"publish")
    pub_pid,_=g.run(d,p,sdk,g.PUBLISH,root,dict(env,PROTEUS_E2D27_CONTROL=str(pub),
        PROTEUS_E2D30_PHASE="publish",PROTEUS_E2D29_GENESIS="1",PROTEUS_E2D42_GENESIS="publish-only",
        PROTEUS_E2D38_PROFILE_PIN=pin,PROTEUS_TEST_E2D44_PROFILE_JSON=profile))
    # No publication snapshot, receipt, or prior worker survives in controller
    # memory as a capability. The launch evidence is compared independently.
    p.reaped(pin_pid,pub_pid)
    published=p.record(pub,"published-genesis.json")
    assert set(published)=={"init","request","reply","launch"}
    launch=published["launch"]
    binding=launch["binding"]
    assert launch["expected_head"]=={"state":"sealed_base"}
    assert published["request"]["expected_session_id"]==binding["session_id"]
    assert published["init"]["backend"]==donor and published["init"]["profile"]["effective_sha256"]==pin
    assert published["reply"]["binding"]==binding
    exported_path=p.private_path(root,published["init"]["profile"]["path"])
    assert exported_path.stat().st_size==len(profile.encode("utf-8"))
    assert exported_path.read_bytes()==profile.encode("utf-8")
    assert g.sha(exported_path)==published["init"]["profile"]["file_sha256"]
    assert not any((pub/name).exists() for name in ("bootstrap.json","result.json","selected-sdk-bound.json"))
    before=g.witness(p,d,root,custody,launch)
    initial=published["reply"]["seed"]["conversation"]["messages"]
    assert len(initial)==2
    pids=[pin_pid,pub_pid]

    common=dict(env,PROTEUS_E2D30_PHASE="resume",PROTEUS_E2D27_SDK_BIN=str(sdk),PROTEUS_E2D27_SDK_SHA256=sdk_sha)
    out=p.mk(root,"first")
    pid,log=g.run(d,p,core,g.BASE+FIRST,root,dict(common,PROTEUS_E2D27_CONTROL=str(out),
                                                  PROTEUS_TEST_E2D45_CHECKPOINT_SHAPE="1"))
    shape=decode_report(log,"E2D45_CHECKPOINT_SHAPE")
    assert shape==dict(tool_results=0,bound_preparation=False,history_replacement=False,
                       assistant_text_only=True,report_count=1,advisory_only=True,acknowledged=True)
    ready_raw,=re.findall(r'(\{"type":"http_ready","origin":"http://127\.0\.0\.1:[0-9]+"\}|'
                         r'\{"origin":"http://127\.0\.0\.1:[0-9]+","type":"http_ready"\})',log)
    ready=json.loads(ready_raw)
    assert 0<int(ready["origin"].rsplit(":",1)[-1])<=65535
    boot,report=p.record(out,"bootstrap.json"),decode_report(log,"E2D29_CORE_RESULT")
    first=check_first_end(p,out,pid,boot,report,binding,initial)
    assert boot["launch"]==launch
    assert boot["source_seed_sha256"]==published["reply"]["canonical_seed_sha256"]
    assert p.record(out,"matched-genesis.json")=={k:published[k] for k in ("init","request","reply")}
    assert p.record(out,"selected-sdk-bound.json")==dict(module_id="selected-sqlite",worker_pid=first["worker_pid"],
        rejected_raw_id=True,rejected_wrong_launch=True,rejected_duplicate_claim=True)
    assert report["matched_genesis_constructor"] is True and report["named_sdk_module"]=="selected-sqlite"
    assert report["exact_protected_http"] is True and report["http_token_required"] is True
    assert report["history_before"]==2 and report["history_after"]==4 and report["wrong_alias_refused"] is True
    assert report["source_cutoff"]==published["reply"]["source_cutoff"]
    assert g.witness(p,d,root,custody,boot["launch"])==before
    pids.extend((pid,first["worker_pid"],first["reader_pid"]))
    p.reaped(*pids)

    assert len(set(pids))==len(pids)
    assert g.sha(exported_path)==published["init"]["profile"]["file_sha256"]
    pids.append(post_exit_read(d,p,sdk,temp,pin,published["init"],published["request"],
                               first["history"],first["revision"],pids))
    assert g.witness(p,d,root,custody,boot["launch"])==before
    assert g.sha(exported_path)==published["init"]["profile"]["file_sha256"]
    print("E2D45_SOCKET_CONTINUATION="+json.dumps(dict(donor=donor,receiver="sqlite",
        history=[2,4],revision=first["revision"],pids=pids,
        publisher_exited=True,connected_private_loopback=True,http_token_required=True,
        wrong_alias_refused=True,independently_matched_v1=True,stable_receiver_inode=True,
        exact_rows_read_after_core_and_sdk_exit=True,workflow="coding.single_loop",
        checkpoint_shape=shape,
        donor_and_sibling_unchanged=True,ordinary_storage_fallback=False,
        selected_sdk_module="selected-sqlite",compiled_libtest_socket=True,installed_product=False)),flush=True)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("previous",type=Path)
    a.add_argument("durable",type=Path)
    a.add_argument("earlier",type=Path)
    a.add_argument("elf",nargs=4,type=Path)
    a.add_argument("--core-sha256",required=True)
    a.add_argument("--sdk-sha256",required=True)
    args=a.parse_args()
    if not __debug__:
        raise SystemExit("requires Python assertions")
    os.umask(0o077)
    g=pinned_previous(args.previous.resolve(strict=True))
    d=g.load_durable(args.durable.resolve(strict=True))
    p=d.previous(args.earlier.resolve(strict=True))
    bins=[x.resolve(strict=True) for x in args.elf]
    assert tuple(map(g.sha,bins))==(args.core_sha256,args.sdk_sha256,d.REFERENCE,d.LEGACY)
    d.own_descendants()
    with tempfile.TemporaryDirectory(prefix="proteus-e2d45-") as td:
        for donor in ("jsonl","sqlite"):
            scenario(g,d,p,p.mk(Path(td),donor),donor,bins,args.sdk_sha256)

if __name__=="__main__":
    main()
