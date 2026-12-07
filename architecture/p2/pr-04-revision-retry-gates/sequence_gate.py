#!/usr/bin/env python3
"""Drive only reviewed private stock Core/SDK binaries on disposable local facts."""
import re, argparse, copy, json, shutil, stat, tempfile, uuid
from pathlib import Path
import generation_gate as g

PIPELINE_SHA256 = "c8e98b65eb5b72c8580f021f3bf121df1fabf759bc39446524ea3bc07688feb6"
WORKER = "7904f6388b21f1677cc0f706189adcc4b939e17c710edf9b96dd50f010e560dc"
WORKER_PIN = "86837f03902e7485e1c0d383328428ce380e97d3"
need = g.need
PRECONDITION = {"sqlite":"invalid completion precondition",
                "jsonl":"expected ExecutionLog completion for the admitted execution"}
CONFLICT = {"sqlite":"execution completion retry differs from committed fact",
            "jsonl":"conflicting ExecutionLog completion retry"}

def payload(req):
    return req["params"]["params"]
def refusal(trace,expected):
    frames=trace["frames"]
    need(trace["code"]==0 and trace["stderr"]=="" and [x["request"]["method"] for x in frames]
         ==["initialize","append_accepted"] and frames[0]["response"] is not None
         and frames[0]["response"]["result"]["exports"][0]["slot"]=="record_store",
         "SDK did not initialize cleanly or missing ordered append exchange")
    tail=frames[-1]["response"]
    need(tail is not None and "result" not in tail and
         tail["error"]=={"code":-32000,"message":expected},
         "expected application-level refusal, got "+repr(tail))
    return tail["error"]["code"]

def case(exe,worker,kind,path):
    home=g.mkdir(path/"home")
    seeds=g.mkdir(path/"seed")
    seed=g.run_core(exe,worker,seeds,home,kind,"run",path,"seed")
    healthy=g.run_core(exe,worker,seeds,home,kind,"show",path,"seed-read")
    need(seed["code"]==0 and healthy["code"]==0 and seed["stdout"]==healthy["stdout"]
         and healthy["opens"]==["host"],"seed/reopen CLI receipt mismatch")
    expected=json.loads(seed["stdout"])["receipt"]
    need(expected["sequence"]==2 and expected["accepted"]["result"]==g.KNOWN_RESULT,
         "incorrect typed seed")
    need(g.result(seed["wire"],("initialize","append_accepted"),bridged=True)==expected,
         "seed was not an actual worker append")
    need(g.result(healthy["wire"],("initialize","accepted"),bridged=True)
         ==dict(state="verified_accepted",receipt=expected),"seed not cold verified")
    init,append=[r["request"] for r in seed["wire"]["frames"]]
    reopen,read=[r["request"] for r in healthy["wire"]["frames"]]
    H1=g.get_cfg(init)["admission"]; H2=payload(append)["row"]
    need(payload(append)["expected_sequence"]==1 and H2["sequence"]==2
         and H2["fact"]["candidate"]==expected["accepted"]
         and H2["operation_id"]==expected["operation_id"],"unexpected seed wire identity")
    root=g.mkdir(path/"test")
    [seed_event]=seeds.iterdir()
    event=g.mkdir(root/seed_event.name)
    primary_ref=None
    sessions={}
    brief={}

    wrong_predecessor=copy.deepcopy(append)
    payload(wrong_predecessor)["expected_sequence"]=0
    already_completed=copy.deepcopy(append)
    payload(already_completed)["expected_sequence"]=2
    conflicting=copy.deepcopy(append)
    conflicting_result=payload(conflicting)["row"]["fact"]["candidate"]["result"]
    conflicting_result["sum"]+=1
    # A different but contract-possible result for the original typed request:
    # no new UUID, no invalid schema, deliberately not a correctness oracle.
    need(conflicting_result==dict(count=4,min=-4,max=10,sum=12)
         and payload(conflicting)["row"]["operation_id"]==H2["operation_id"],
         "conflict must be one semantic scalar only")
    foreign_id=copy.deepcopy(append)
    payload(foreign_id)["row"]["operation_id"]=str(uuid.uuid5(uuid.UUID(H2["operation_id"]),
                                                              "synthetic alternate operation id"))
    need(payload(foreign_id)["row"]["operation_id"]!=H2["operation_id"],"operation id not distinct")

    def rpc(label,requests):
        trace=g.sdk_session(worker,event,kind,requests)
        sessions[label]=trace
        return trace
    born=rpc("birth_H1",[init]);g.result(born,("initialize",))
    primary,identity,one=g.physical(root,kind)
    need(one==[(1,H1["operation_id"],H1)] and identity["incarnation"]==H1["generation"],
         "fresh physical H1 not exact")
    primary_ref=g.identity(primary)
    slot_lock=primary.parent.parent/("."+primary.parent.name+".write.lock")
    lock_path=str(slot_lock.relative_to(root))
    lock_ref=g.identity(slot_lock)
    last_owner_stamp=slot_lock.read_bytes()
    # A legitimate duplicate may open a writable fd without modifying data;
    # observe MODIFY/ATTRIB/DELETE_SELF/MOVE_SELF, not CLOSE_WRITE.
    mon=g.Monitor(primary,0x002 | 0x004 | 0x400 | 0x800)
    try:
        one_snapshot=g.snapshot(root)
        last_snapshot=one_snapshot
        def stable(prior,expected_rows,trace):
            nonlocal last_owner_stamp,last_snapshot
            current=g.snapshot(root)
            old,new=g.durable(prior),g.durable(current)
            # Writer ownership records `pid=...\n` in one known coordinate.
            # Exclude only that mutable stamp; require same inode and signed
            # stamp of the real worker if bytes change, never a missing file.
            need(lock_path in old and lock_path in new and g.identity(slot_lock)==lock_ref
                 and slot_lock.stat().st_nlink==1 and stat.S_ISREG(slot_lock.lstat().st_mode),
                 "writer lease identity changed")
            old.pop(lock_path);new.pop(lock_path)
            stamp=slot_lock.read_bytes()
            rewritten=stamp!=last_owner_stamp
            if rewritten:
                need(stamp==f"pid={trace['pid'][0]}\n".encode(),
                     "writer lease did not stamp the actual producer pid")
            last_owner_stamp=stamp
            need(old==new,"durable tree changed: "+str(g.changed(old,new)))
            seen,seen_identity,rows=g.physical(root,kind)
            need(rows==expected_rows and seen_identity==identity
                 and g.identity(seen)==primary_ref,"new row, changed physical identity, or corrupt record")
            need(not mon.drain(),"primary was modified during a no-op probe")
            operational_delta=sorted({Path(x).name for x in g.changed(last_snapshot,current) if x!=lock_path})
            last_snapshot=current
            return operational_delta,rewritten
        def short(label,trace,method,expected_rows,prior,code=None,projection=None):
            filesystem,rewritten=stable(prior,expected_rows,trace)
            r=trace["frames"][1]["request"]
            info=dict(method=method,physical_head=len(expected_rows),
                      expected_sequence=payload(r).get("expected_sequence"),
                      durable_tree_unchanged=True,observed_primary_modify=False,
                      operational_sidecars_changed=filesystem,writer_lock_pid_stamp_rewritten=rewritten)
            if code is not None: info["terminal_sdk_application_error_code"]=code
            if projection is not None: info["projection_or_outcome"]=projection
            brief[label]=info
        label="H1_stale_expected_0"
        t=rpc(label,[reopen,wrong_predecessor])
        short(label,t,"append_accepted",one,one_snapshot,code=refusal(t,PRECONDITION[kind]))
        need(not brief[label]["writer_lock_pid_stamp_rewritten"],"wrong predecessor rewrote writer stamp")
        label="H1_read_after_refusal"
        t=rpc(label,[reopen,read])
        need(g.result(t,("initialize","accepted"))=={"state":"unconfirmed"},"H1 false completion")
        short(label,t,"accepted",one,one_snapshot,projection="unconfirmed")

        label="H1_to_H2_expected_1"
        t=rpc(label,[reopen,append])
        need(g.result(t,("initialize","append_accepted"))==expected,"first valid append receipt wrong")
        _,same_identity,two=g.physical(root,kind)
        need(same_identity==identity and two==[*one,(2,H2["operation_id"],H2)]
             and g.identity(primary)==primary_ref,"exact one expected append missing")
        need(not g.equivalent(one_snapshot,g.snapshot(root)),"append did not persist")
        mon.drain() # Clear legitimate completion modifications before later no-op probes.
        two_snapshot=g.snapshot(root)
        last_snapshot=two_snapshot
        last_owner_stamp=slot_lock.read_bytes()
        brief[label]=dict(method="append_accepted",expected_sequence=1,physical_head=2,
                          projection_or_outcome="verified_matching_receipt",new_rows=1)
        label="H2_identical_replay_expected_1"
        t=rpc(label,[reopen,append])
        need(g.result(t,("initialize","append_accepted"))==expected,"exact cold retry receipt mismatch")
        short(label,t,"append_accepted",two,two_snapshot,projection="same_receipt")

        for label,req,diag in (
            ("H2_stale_expected_0",wrong_predecessor,PRECONDITION[kind]),
            ("H2_current_head_expected_2",already_completed,PRECONDITION[kind]),
            ("H2_changed_sum_same_operation",conflicting,CONFLICT[kind]),
            ("H2_different_operation_expected_1",foreign_id,PRECONDITION[kind]),
        ):
            t=rpc(label,[reopen,req])
            short(label,t,"append_accepted",two,two_snapshot,code=refusal(t,diag))
            if diag==PRECONDITION[kind]:
                need(not brief[label]["writer_lock_pid_stamp_rewritten"],"malformed completion rewrote writer stamp")

        label="H2_cold_read_after_retries"
        t=rpc(label,[reopen,read])
        need(g.result(t,("initialize","accepted"))==dict(state="verified_accepted",receipt=expected),
             "cold verification lost/wrote/change original result")
        short(label,t,"accepted",two,two_snapshot,projection="verified_accepted")
    finally:
        mon.close()
    procids=[tuple(t["pid"]) for t in sessions.values()]
    need(len(set(procids))==len(procids),"probes did not use independent reopened worker processes")
    return (dict(cases=brief,worker_processes_in_probe=len(procids),fact_types=[v[2]["fact"]["type"] for v in two],
                 result=expected["accepted"]["result"],receipt_sha256=g.sha(g.canonical(expected)),
                 exact_h1_to_h2_row_count=True,same_physical_primary=True),
            dict(initial_seed=seed,initial_seed_cold_read=healthy,sessions=sessions,
                 initial_snapshot=one_snapshot,terminal_snapshot=two_snapshot,final_facts=two))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("core",type=Path);p.add_argument("worker",type=Path)
    p.add_argument("compact",type=Path);p.add_argument("--private-full",type=Path)
    p.add_argument("--core-sha",default=g.CORE_SHA);p.add_argument("--worker-sha",default=WORKER)
    a=p.parse_args()
    need(all(re.fullmatch("[a-f0-9]{64}",x) for x in (a.core_sha,a.worker_sha)),"expected both binary SHA-256 digests")
    core=a.core.resolve(strict=True);worker=a.worker.resolve(strict=True)
    need(g.digest(Path(g.__file__))==PIPELINE_SHA256,"unsealed copied process driver")
    need(g.digest(core)==a.core_sha and g.digest(worker)==a.worker_sha,"binary provenance mismatch")
    suites={};debug={}
    with tempfile.TemporaryDirectory(prefix="proteus-sequence-") as d:
        root=Path(d);exes=g.mkdir(root/"private-exe")
        host=exes/"host"
        shutil.copy2(core,host);host.chmod(0o700)
        need(g.digest(host)==a.core_sha,"not the sealed host copy")
        for kind in ("sqlite","jsonl"):
            suites[kind],debug[kind]=case(host,worker,kind,g.mkdir(root/kind))
        need(g.digest(core)==g.digest(host)==a.core_sha and g.digest(worker)==a.worker_sha,
             "native binary changed")
    out=dict(binaries={"core":{"pin":"3275258","sha256":a.core_sha},
                          "worker":{"pin":"0016/"+WORKER_PIN,"sha256":a.worker_sha}},
             proved="private ExecutionLog/v1 completion and exact duplicate semantics",
             limitation="synthetic aggregate candidate, no concurrent/crash/recovery or public contract inference; "
                        "reports durable journal bytes, not SQLite temporary sidecars or writer-lock PID stamp",
             cases=suites)
    with a.compact.open("x") as f: json.dump(out,f,indent=2,sort_keys=True);f.write("\n")
    if a.private_full:
        with a.private_full.open("x") as f: json.dump(debug,f,indent=2,sort_keys=True);f.write("\n")
    print("SQLite / JSONL: stale and conflicting retries refused, exact retry returned H2 without appending a row")
if __name__=="__main__": main()
