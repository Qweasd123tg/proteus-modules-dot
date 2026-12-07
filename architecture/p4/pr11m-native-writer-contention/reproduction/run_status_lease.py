#!/usr/bin/env python3
"""Independent same-inode native contender/restart assay after the main v3 run.

Shares the already-pinned corpus driver, never its writable slot. No additional
Open/Fact/Finish, simulated native worker, Core process, or fallback is used.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
from types import ModuleType
from tempfile import mkdtemp

from lease_witness import LeaseWitness, canonical, require, sha

DRIVER_FILES = ("sqlite_passive_snapshot.py","unary_payload_oracle.py","worker_v3.py","run_native_v3.py")


def import_driver(path, hashes):
    canonical(path,directory=True)
    wanted = dict(spec.split("=",1) for spec in hashes)
    require(set(wanted)==set(DRIVER_FILES) and len(hashes)==len(wanted),
            "four exact separately pinned corpus driver files required")
    codes = []
    for name in DRIVER_FILES:
        source = path/name
        canonical(source)
        code = source.read_bytes()
        require(hashlib.sha256(code).hexdigest()==wanted[name],
                "corpus helper fingerprint mismatch")
        codes.append((source, compile(code, str(source), "exec", dont_inherit=True)))
    # Execute only the independent pinned source bytes. Do not consult
    # __pycache__ or a broader environment's module search path.
    for source, compiled in codes:
        module=ModuleType(source.stem)
        require(source.stem not in sys.modules,"conflicting live module")
        module.__file__=str(source)
        sys.modules[source.stem]=module
        exec(compiled,module.__dict__)
    return sys.modules["run_native_v3"]


def assay(a, d):
    for p,h in ((a.report,a.report_sha),(a.source_db,a.source_db_sha),(a.worker,a.worker_sha)):
        canonical(p,cap=128 << 20)
        require(sha(p)==h,"independently pinned source report, DB or ELF differs")
    canonical(a.out,directory=True)
    require(not a.out.stat().st_mode & 0o077, "artifact root is not private")
    closed=json.loads(a.report.read_bytes())
    physical=d.observe(a.source_db)
    require(closed["worker_sha256"]==a.worker_sha and closed["actual_spawn_count"]==1
            and closed["manifest"]["protocol_version"]=="v3"
            and closed["exact_closed_after"]==physical
            and physical["head"]=={"session_seq":3,"history_revision":5}
            and len(physical["ordered_attempts"])==3,
            "source must be the independently verified exact closed native v3 result")
    tip=d.receipt(physical["ordered_attempts"][-1])
    body=d.read_terminal(a.source_db,3)
    require(d.digest(body.encode("utf-8"))==tip["body_sha256"],"stored exact terminal body mismatch")
    binding={k:physical[k] for k in ("scope","log_id","session_id")}
    binding["incarnation"]=physical["generation"]
    launch={"binding":binding,"base_history_revision":physical["base_history_revision"],
            "base_seal_sha256":physical["base_seal_sha256"],
            "expected_head":{"state":"terminal","receipt":tip},"mode":"continue_existing"}
    d.check_launch(launch)
    scope,log=binding["scope"],binding["log_id"]
    case=Path(mkdtemp(prefix="status-lease.",dir=a.out))
    root=case/"carrier"
    root.mkdir(mode=0o700)
    (root/scope).mkdir(mode=0o700)
    (root/scope/log).mkdir(mode=0o700)
    db=root/scope/log/"conversation.sqlite"
    source_lock=a.source_db.parent.parent/f".{log}.write.lock"
    canonical(source_lock,cap=64)
    lock_sha=sha(source_lock)
    lock=root/scope/source_lock.name
    shutil.copyfile(a.source_db,db); db.chmod(0o600)
    shutil.copyfile(source_lock,lock); lock.chmod(0o600)
    contender_stderr=case/"busy.stderr"
    argv=d.command(a.worker,root)
    print(case,flush=True)
    pins={a.source_db:a.source_db_sha,a.report:a.report_sha,source_lock:lock_sha,a.worker:a.worker_sha}
    with LeaseWitness(root,scope,log,a.worker_sha,a.source_db_sha,source_pins=pins) as w:
        def status(peer):
            request={"binding":binding,"request":{"op":"terminal_status","owner":tip["owner"]}}
            answer=peer.invoke(request)
            require("result" in answer,"actual status request not committed")
            got=answer["result"]
            require(d.check_pair(request,got)=="committed" and got["response"]["terminal"]==
                    {"receipt":tip,"body":body},"status did not preserve original receipt and exact wire body")
            return {"reply_id":answer["id"],"wire_sha256":d.digest(peer.last_rpc["in_wire"]),
                    "body_sha256":tip["body_sha256"],"record_sha256":tip["record_sha256"]}
        with (case/"owner.stderr").open("xb") as stderr, d.Worker(argv,stderr,generation=41) as owner:
            owner.initialize(launch)
            owner_pid=w.owned("healthy exact writer after initialize")
            same_before=status(owner)
            try:
                with contender_stderr.open("xb") as err, d.Worker(argv,err,generation=42) as contender:
                    new_pid=w.worker_in_tree(contender.proc.pid)
                    w.contender(new_pid)
                    contender.initialize(launch)
            except ValueError as exc:
                # Factory fails under the stable lock before any successful
                # hello. The current SDK reports fatal initialization via EOF
                # and stderr; parse/authority failures must not count.
                require(str(exc)=="real child EOF before matching framed reply",
                        "contender did not reach same-slot native initialization")
            else:
                raise AssertionError("competing same-slot worker unexpectedly initialized")
            require(contender.sequence==0 and not contender.last_rpc and not contender.buffer,
                    "unexpected output before rejected initialize")
            w.refused(new_pid, contender.proc.returncode, contender_stderr.read_text(),
                      outbound_invocations=0)
            require(owner_pid==w.owned("owner still holds lease and answers after denial"),
                    "contender altered owner")
            same_after=status(owner)
            require(owner.sequence==3,"unexpected owner-side operation count")
        w.released("old native peer known exited; same stable lock reusable")
        require(d.observe(db)==physical,"closed tip changed after contender or live status")
        with (case/"recovery.stderr").open("xb") as stderr, d.Worker(argv,stderr,generation=43) as recovered:
            recovered.initialize(launch)
            require(w.owned("explicit selected restart reacquired same inode")!=owner_pid,
                    "recovery did not use a fresh native peer")
            cold_after=status(recovered)
            require(recovered.sequence==2,"duplicate operation or non-status on explicit recovery")
        w.released("explicit recovery writer known exited")
        proof=w.finish()
    require(d.observe(db)==physical,"selected physical rows changed after explicit status-only restart")
    return case, proof | {
        "original_source_report_sha256":a.report_sha,"selected_scope":scope,"selected_log_id":log,
        "database_incarnation":binding["incarnation"],"head":physical["head"],
        "the_three_worker_spawns_are_explicit":True,"wire_generation_original_contender_recovery":[41,42,43],
        "exact_status_before":same_before,"exact_status_after_denial":same_after,"exact_status_after_restart":cold_after,
        "new_open_fact_finish_calls":0,"legacy_root_mounted":False,
        "read_only_worker_mode_tested":False,"core_broker_recovery_tested":False,
        "clean_explicit_recovery_uses_new_verified_writer_with_status_only":True,
        "lost_terminal_ack_or_crash_recovery_tested":False,
    }


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("driver-dir","worker","report","source-db","out"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("worker-sha","report-sha","source-db-sha"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--pin-driver",action="append",required=True,metavar="FILENAME=SHA256")
    a=p.parse_args()
    d=import_driver(a.driver_dir,a.pin_driver)
    case,result=assay(a,d)
    target=case/"lease-result.json"
    with target.open("x") as out:
        out.write(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(sha(target),target,flush=True)


if __name__=="__main__":
    main()
