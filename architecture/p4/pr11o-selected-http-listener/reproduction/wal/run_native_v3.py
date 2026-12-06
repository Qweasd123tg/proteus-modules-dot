#!/usr/bin/env python3
"""Run one actual selected Modules child behind the closed Conversation v3 wire.

Only a private copy of an exact already-created synthetic SQLite slot is mounted.
This is not a stock Proteus Core startup or model execution. New bodies are
deterministic opaque JSON vectors, not a regenerated ordinary chat.
"""
import argparse
import hashlib
import importlib.util
import json
from contextlib import closing,nullcontext
from pathlib import Path
import shutil
import sqlite3
import tempfile
import uuid

from sqlite_passive_snapshot import observe,safe_db,sha
from unary_payload_oracle import CAP,check_launch,check_pair,need
from worker_v3 import METHOD, MODE, Worker, command


def canonical(v):
    return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def exact(p,want):
    need(p==p.resolve(strict=True) and p.is_file() and sha(p)==want,
         "trusted fixture or worker differs from independently pinned bytes")
    return p


def private(p):
    need(p==p.resolve(strict=True) and p.is_dir() and not p.stat().st_mode&0o077,
         "use a canonical private artifact root")


def read_terminal(db,seq):
    safe_db(db)
    before=sha(db)
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro&immutable=1",uri=True,timeout=1)) as r:
        [(row,)]=r.execute("SELECT payload FROM journal WHERE sequence=?",(seq,)).fetchall()
    need(sha(db)==before,"reader changed or raced selected DB")
    return row[48:].decode("utf-8","strict")


def receipt(tip):
    t=tip["terminal"]
    return {
       "owner":tip["owner"],"predecessor":tip["expected"],
       "current":{"session_seq":t["session_seq"],"history_revision":t["history_revision"]},
       "record_sha256":t["record_sha256"],"body_sha256":t["opaque_payload_sha256"],
    }


def prepare(a,case):
    source=exact(a.source_db,a.source_db_sha)
    native=json.loads(exact(a.prior_native_receipt,a.prior_native_receipt_sha).read_bytes())
    old=observe(source)
    need(old["head"]=={"session_seq":2,"history_revision":4} and len(old["ordered_attempts"])==2 and
         native["phase"]=="two-turn" and native["latest_outcome_confirmed"] is True and len(native["turns"])==2,
         "native real predecessor not exact closed two-turn fixture")
    for k in ("scope","log_id","session_id","generation","base_seal_sha256"):
        need(old[k]==native[k],"previous independent native/physical binding differs")
    for v,p in zip(old["ordered_attempts"],native["turns"]):
        m=receipt(v)
        need(m["owner"]=={k:p[k] for k in m["owner"]} and m["predecessor"]==p["predecessor"] and
             m["current"]==p["cold_boundary"] and m["record_sha256"]==p["record_sha256"] and
             v["terminal"]["typed_body_sha256"]==p["body_sha256"],
             "native verified prior terminal receipts not the actual closed SQLite rows")
    binding={k:old[k] for k in ("scope","log_id","session_id")}
    binding["incarnation"]=old["generation"]
    physical_last=read_terminal(source,2)
    tip=receipt(old["ordered_attempts"][-1])
    need(digest(physical_last.encode("utf-8"))==tip["body_sha256"],"raw predecessor body digest fails")
    launch={"binding":binding,"base_history_revision":old["base_history_revision"],
            "base_seal_sha256":old["base_seal_sha256"],
            "expected_head":{"state":"terminal","receipt":tip},"mode":"continue_existing"}
    check_launch(launch)
    original_lock=source.parent.parent/("."+old["log_id"]+".write.lock")
    need(original_lock==original_lock.resolve(strict=True) and original_lock.is_file() and
         0<original_lock.stat().st_size<128,"no existing pinned scoped carrier lock")
    lock_sha=sha(original_lock)
    root=case/"carrier"; root.mkdir(mode=0o700)
    scope=root/old["scope"]; scope.mkdir(mode=0o700)
    selected=scope/old["log_id"]; selected.mkdir(mode=0o700)
    db=selected/source.name
    lock=scope/original_lock.name
    shutil.copyfile(source,db);db.chmod(0o600)
    shutil.copyfile(original_lock,lock);lock.chmod(0o600)
    need(not source.samefile(db) and not lock.samefile(original_lock) and
         observe(db)==old and sha(original_lock)==lock_sha,
         "scratch selected copy not byte identical to clean independent baseline")
    (case/"launch-plan.json").write_text(json.dumps(launch,indent=2,sort_keys=True)+"\n")
    (case/"before.json").write_text(json.dumps(old,indent=2,sort_keys=True)+"\n")
    return source,original_lock,lock_sha,root,db,lock,old,launch,physical_last


def v3_run(a,case,root,db,lock,old,launch,old_opaque,lease=None):
    w=exact(a.worker,a.worker_sha)
    binding=launch["binding"]
    old_tip=launch["expected_head"]["receipt"]
    owner={key:str(uuid.uuid5(uuid.UUID(binding["session_id"]),f"pr11m-vector-{key}"))
           for key in ("opened_id","execution_id","terminal_operation_id")}
    factid=str(uuid.uuid5(uuid.UUID(binding["session_id"]),"pr11m-vector-fact"))
    other_owner=dict(owner,execution_id=str(uuid.uuid5(uuid.UUID(binding["session_id"]),"pr11m-foreign-owner")))
    predecessor=old["head"]
    after={"session_seq":3,"history_revision":5}
    # Valid bounded UTF-8 strings, passed opaquely to the already-admitted leaf.
    # Terminal envelope contains a separately pinned example semantic body hash
    # so the independent physical scanner can also check the old inner format.
    opening=canonical({"witness":"private-v3-vector","kind":"opening","owner":owner,"expected":predecessor})
    fact=canonical({"witness":"private-v3-vector","kind":"fact","owner":owner,"text":"стойкий тест"})
    inner={"witness":"private-v3-vector","kind":"terminal","owner":owner,"expected":predecessor}
    terminal=canonical({"body":inner,"body_sha256":digest(canonical(inner).encode("utf-8"))})
    events=[]
    p0=lock.stat()
    with (case/"private-native-stderr.log").open("xb") as stderr, Worker(command(w,root),stderr) as child:
        def record(label,repl,op):
            event={"phase":label,"op":op,"id":child.last_rpc["id"],
                   "outbound_frame_sha256":digest(child.last_rpc["out_wire"]),
                   "inbound_frame_sha256":digest(child.last_rpc["in_wire"])}
            if "error" in repl:
                need(type(repl["error"].get("code")) is int,"bad framed error")
                event["rpc_error_code"]=repl["error"]["code"]
            else:
                node=repl["result"].get("response")
                event["result"]=node["result"] if node else "initialize_manifest"
            events.append(event)
        manifest=child.initialize(launch)
        record("typed_initialize",{"result":manifest},"initialize")
        need(lock.stat().st_ino==p0.st_ino,"actual initialized writer replaced stable lock")
        if lease:
            lease.owned("after exact worker manifest")
        def invoke(label,r,error_expected=False):
            q={"binding":binding,"request":r}
            response=child.invoke(q)
            record(label,response,r["op"])
            if error_expected:
                need("error" in response,"invalid transport vector did not fail")
                return
            need("result" in response,"valid authorized transport request failed at "+label)
            result=response["result"]
            return check_pair(q,result),result["response"]
        def status_o(label,x,want):
            kind,ans=invoke(label,dict(op="terminal_status",owner=x))
            need(kind==want,"status returned incorrect physical result")
            return ans
        t0=status_o("prior_exact_status",old_tip["owner"],"committed")["terminal"]
        need(t0["receipt"]==old_tip and t0["body"]==old_opaque,"initial status did not match exact prior raw body")
        invoke("wrong_predecessor",dict(op="open",owner=owner,predecessor={"session_seq":1,"history_revision":3},body=opening),
               error_expected=True)
        status_o("absent_after_wrong_predecessor",owner,"absent")
        invoke("bounded_body_plus_one",dict(op="open",owner=owner,predecessor=predecessor,body="a"*(CAP+1)),
               error_expected=True)
        status_o("absent_after_oversize",owner,"absent")
        need(invoke("fresh_exact_open",dict(op="open",owner=owner,predecessor=predecessor,body=opening))[0]=="opened",
             "positive Open did not create one new durable attempt")
        invoke("wrong_owner_fact",dict(op="fact",owner=other_owner,fact_id=factid,prior_count=0,body=fact),
               error_expected=True)
        s0=status_o("same_open_after_wrong_owner",owner,"unconfirmed")
        need(s0["predecessor"]==predecessor and s0["fact_count"]==0,"wrong owner changed fact count/head")
        if lease:
            lease.owned("same worker after negatives and accepted Open")
        _,facts=invoke("exact_one_fact",dict(op="fact",owner=owner,fact_id=factid,prior_count=0,body=fact))
        _,response=invoke("exact_finish",dict(op="finish",owner=owner,predecessor=predecessor,fact_count=1,
                                               next_history_revision=after["history_revision"],body=terminal))
        seen_terminal=response["terminal"]
        s2=status_o("same_live_worker_committed_status",owner,"committed")["terminal"]
        need(seen_terminal==s2 and s2["receipt"]["current"]==after and s2["body"]==terminal,
             "same retained worker did not return original terminal bytes")
        t1=status_o("old_terminal_unaffected",old_tip["owner"],"committed")["terminal"]
        need(t1==t0,"older terminal silently changed under new durable turn")
        if lease:
            lease.owned("after exact committed status")
    if lease:
        lease.released("same original lease available after real worker exit")
    post=observe(db)
    need(lock.stat().st_ino==p0.st_ino and all(post[k]==old[k] for k in
         ("scope","log_id","generation","session_id","base_history_revision","base_seal_sha256")) and
         post["head"]==after and len(post["ordered_attempts"])==3 and post["ordered_attempts"][:2]==old["ordered_attempts"],
         "physical previous bytes changed or rejected calls left extra rows")
    new=post["ordered_attempts"][-1]
    need(new["opening"]["body_sha256"]==digest(opening.encode("utf-8"))
         and len(new["facts"])==1 and new["facts"][0]["id"]==factid
         and new["facts"][0]["body_sha256"]==digest(fact.encode("utf-8"))
         and new["facts"][0]["record_sha256"]==facts["record_sha256"]
         and receipt(new)==s2["receipt"] and read_terminal(db,3)==terminal,
         "closed raw SQLite differs from exact live process receipts/vectors")
    return manifest,events,post


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("source-db","prior-native-receipt","out","worker"):
        p.add_argument("--"+k,type=Path,required=k!="worker")
    for k in ("source-db-sha","prior-native-receipt-sha","worker-sha"):
        p.add_argument("--"+k,required=k!="worker-sha")
    p.add_argument("--prepare-only",action="store_true")
    p.add_argument("--lease-witness",type=Path)
    p.add_argument("--lease-witness-sha")
    a=p.parse_args()
    private(a.out)
    case=Path(tempfile.mkdtemp(prefix="real-v3." if not a.prepare_only else "prepare-only.",dir=a.out))
    print(case,flush=True)
    source,ol,lsha,root,db,lock,old,launch,opaque=prepare(a,case)
    if a.prepare_only:
        need(a.worker is None and a.worker_sha is None,"prepare-only must not accept any worker")
        print(json.dumps({"prepared_exact_closed_origin":True,"selected_db_initial_sha256":old["database_file_sha256"],
                          "native_worker_launched":False,"legacy_fs_mounted":False},indent=2))
        return
    need(a.worker and a.worker_sha,"exact separately built worker and SHA required")
    optional=None
    if a.lease_witness:
        artifact=exact(a.lease_witness,a.lease_witness_sha)
        spec=importlib.util.spec_from_file_location("independent_lease",artifact)
        mdl=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mdl)
        optional=mdl.LeaseWitness(root,old["scope"],old["log_id"],a.worker_sha,old["database_file_sha256"],
                 source_pins={source:a.source_db_sha,ol:lsha,a.prior_native_receipt:a.prior_native_receipt_sha})
    with optional if optional is not None else nullcontext() as lease:
        manifest,events,post=v3_run(a,case,root,db,lock,old,launch,opaque,lease)
        lease_report=lease.finish(expect_main_unchanged=False) if lease else None
    if lease_report:
        (case/"lease.json").write_text(json.dumps(lease_report,indent=2,sort_keys=True)+"\n")

    need(sha(source)==a.source_db_sha and sha(ol)==lsha and sha(a.worker)==a.worker_sha and
         sha(a.prior_native_receipt)==a.prior_native_receipt_sha,"one independently pinned original changed")
    report=dict(worker_sha256=a.worker_sha,actual_spawn_count=1,wire_mode=MODE,manifest=manifest,v3_timeline=events,
                exact_closed_before=old,exact_closed_after=post,prior_rows_unchanged=True,
                failed_body_head_and_owner_cases_no_extra_rows=True,old_source_inputs_unchanged=True,
                cold_status_is_independent_sqlite_read_after_exit_not_second_worker=True,
                synthetic_opaque_vectors_not_model_or_ordinary_chat=True,
                production_core_launcher_tested=False,legacy_fs_mounted=False,
                separate_os_lease_samples_verified=lease_report is not None)
    result=case/"success.json";result.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(dict(recorded_real_manifest=True,native_worker_launched=True,worker_sha256=a.worker_sha,
                          exact_appended_boundary=post["head"],report_sha256=sha(result)),indent=2))
 

if __name__=="__main__":
    main()
