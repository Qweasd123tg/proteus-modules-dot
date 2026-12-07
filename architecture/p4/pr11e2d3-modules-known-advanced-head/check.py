#!/usr/bin/env python3
"""Read only the explicitly retained E2d2a receiver; no Core or writer launch."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import stat
import tempfile
from uuid import UUID

E0B = "8bc0ffcc43cd0ec5d23ca7f334bf8e82b6dc553ca4281abf559551f826c9e09b"
COLD = "80d9a2f1acbed1e047f59096fdd20f1e74cd54d83bd5ae3631c61047cfd90bd1"
TEST = "service::handoff::audit::tests::e2d3_advanced::matched_owner_reads_exact_known_advanced_terminal"
MARK = "E2D3_ADVANCED_CONFIRMED"
IDS = ("opened_id","execution_id","terminal_operation_id")


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canon(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()


def uuid(value):
    u = UUID(value)
    require(u.int and str(u) == value, "noncanonical identity")
    return value


def read(path, bounded=16<<20):
    return read_meta(path,bounded)[0]


def read_meta(path, bounded=16<<20):
    require(path.resolve(strict=True) == path, "changed physical path")
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        m=os.fstat(f.fileno())
        require(stat.S_ISREG(m.st_mode) and m.st_nlink==1 and m.st_uid==os.getuid()
                and m.st_size <= bounded, "not a bounded ordinary owned fixture file")
        raw=f.read(bounded+1)
    require(len(raw)==m.st_size, "fixture changed during read")
    return raw,m


def pinned(path,pin):
    raw=read(path)
    require(sha(raw)==pin, "retained independent pin changed")
    return json.loads(raw)


def source(path,pin):
    p=path.resolve(strict=True)
    require(sha(read(p))==pin, "helper source pin changed")
    return runpy.run_path(str(p))


def inside(root,path,dir_=False):
    p=Path(path)
    require(p.is_absolute() and p!=root and p.is_relative_to(root)
            and p.resolve(strict=True)==p, "foreign retained fixture coordinate")
    if dir_:
        m=p.stat()
        require(stat.S_ISDIR(m.st_mode) and m.st_uid==os.getuid() and not m.st_mode&0o077,
                "retained root is not private")
    return p


def packet(base, line, backend, helper, cutover_sha):
    case=pinned(base/"selected-original-case.json",line["old_alias_case_sha256"])
    cut=pinned(base/"artifacts/cutover.json",cutover_sha)
    turn=pinned(base/"artifacts/first-turn.json",line["writer_receipt_sha256"])
    cold=pinned(base/"cold-projection/cold-modules-projection.json",line["cold_projection_sha256"])
    require(case["schema"]==1 and case["backend"]==backend and case["role_path"]==[]
            and case["permission_mode"]=="normal", "retained case is not the trusted fixture profile")
    roots={k:inside(base,case[k],True) for k in ("config_root","workspace_path","prepared_root","receiver_root")}
    require(len(set(roots.values()))==4, "retained fixture roots overlap")
    alias=inside(roots["config_root"],case["retired"]["session_dir"],True)
    sibling=inside(roots["config_root"],case["sibling"]["session_dir"],True)
    sid=uuid(case["retired"]["session"]["session_id"])
    require(sid==cut["session_id"]==turn["session_id"] and alias.name==cut["saved_basename"]
            and alias.parent==sibling.parent and alias!=sibling and
            sid!=uuid(case["sibling"]["session"]["session_id"]), "retained aliases differ")
    prof=inside(roots["config_root"],case["profile_path"])
    require(prof.parent==roots["config_root"] and case["profile_sha256"]==sha(read(prof))==cut["profile_sha256"]
            and case["effective_profile_sha256"]==cut["effective_profile_sha256"], "retained profile differs")
    init=dict(backend=backend,config_root=str(roots["config_root"]),workspace=str(roots["workspace_path"]),
              prepared_root=str(roots["prepared_root"]),receiver_root=str(roots["receiver_root"]),
              profile=dict(path=str(prof),file_sha256=case["profile_sha256"],
                           effective_sha256=case["effective_profile_sha256"],role_path=[],permission="normal"))
    request=dict(saved_basename=alias.name,expected_session_id=sid)
    require(sha(canon(["proteus.private.stock-read-seed-selection/v1",init,request]))==cut["owner_selection_sha256"],
            "retained exact selection digest differs")
    binding=dict(scope=uuid(cut["scope"]),log_id=uuid(cut["log_id"]),
                 session_id=sid,incarnation=uuid(cut["generation"]))
    require(all(turn[k]==cut[k] for k in ("scope","log_id","generation","source_cutoff","base_seal_sha256",
                                         "canonical_seed_sha256","canonical_history_sha256"))
            and sha(canon(cut["seed"]))==cut["canonical_seed_sha256"], "source pins differ from retained writer")
    receiver_slot=inside(roots["receiver_root"],roots["receiver_root"]/binding["scope"]/binding["log_id"],True)
    term=turn["terminal"]
    require(sha(term["body"].encode())==term["body_sha256"], "retained terminal literal differs")
    terminal=dict(owner={k:uuid(term[k]) for k in IDS},predecessor=term["predecessor"],current=term["current"],
                  record_sha256=helper["record_digest"](binding,cut["source_cutoff"]["history_revision"],cut["base_seal_sha256"],term),
                  body_sha256=term["body_sha256"])
    expect_history=sha(canon(turn["messages"]))
    seed_sha=sha(canon(cold["seed"]))
    require(len(turn["messages"])==4 and cold["seed"]["conversation"]["messages"]==turn["messages"] and
            terminal==cold["terminal"] and terminal["current"]==line["exact_head"]==cold["seed"]["conversation"]["revision"]
            and expect_history==turn["final_history_sha256"]==line["history_sha256"]
            and seed_sha==cold["canonical_seed_sha256"] and
            cold["last_history_turn"]==uuid(turn["last_history_turn"]), "independent cold/finish proofs differ")
    expected=dict(session_id=sid,revision=terminal["current"],seed_sha256=seed_sha,
                  history_sha256=expect_history,messages=4,last_history_turn=turn["last_history_turn"])
    inputs=dict(schema=1,init=init,request=request,terminal=terminal,expected_seed_sha256=seed_sha,
                expected_history_sha256=expect_history,expected_last_history_turn=turn["last_history_turn"])
    allow_pid={alias.parent/f".{alias.name}.write.lock",receiver_slot.parent/f".{receiver_slot.name}.write.lock"}
    return inputs,expected,roots,allow_pid,receiver_slot/"conversation.sqlite-shm"


def observe(roots, allow_pid, shm):
    inventory={}
    details={}
    for root in roots.values():
        for p in (root,*sorted(root.rglob("*"))):
            m=p.lstat()
            k=(m.st_dev,m.st_ino,m.st_mode,m.st_uid,m.st_nlink)
            if stat.S_ISDIR(m.st_mode):
                inventory[p]=(k,None)
                continue
            raw,current=read_meta(p)
            require(k==(current.st_dev,current.st_ino,current.st_mode,current.st_uid,current.st_nlink),
                    "guarded inode changed during snapshot")
            inventory[p]=(k,sha(raw))
            if p in allow_pid or p==shm:
                require(stat.S_IMODE(m.st_mode)&0o177==0 and stat.S_IMODE(m.st_mode)&0o600==0o600,
                        "unexpected bookkeeping file mode")
                details[p]=raw
    require(allow_pid <= details.keys() and shm in details, "missing existing bookkeeping inode")
    return inventory,details


def unchanged(before, after, allowed_pid, shm):
    aa,ea=before
    bb,eb=after
    require(aa.keys()==bb.keys() and all(aa[k][0]==bb[k][0] for k in aa), "guarded inode inventory changed")
    changed={k for k in aa if aa[k]!=bb[k]}
    require(changed <= allowed_pid|{shm}, "durable bytes changed outside bookkeeping")
    for p in changed & allowed_pid:
        require(all(re.fullmatch(rb"pid=[1-9][0-9]{0,9}\n", x) and int(x[4:-1]) <= 0xFFFFFFFF
                    for x in (ea[p],eb[p])), "lock contents are not positive PID bookkeeping")
    if shm in changed:
        require(len(ea[shm])==len(eb[shm])==32768,"unexpected SQLite SHM change size")
    return dict(existing_pid_updates=len(changed & allowed_pid),existing_sqlite_shm_changed=shm in changed,
                durable_inodes_and_bytes_unchanged=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("run","e0b-controller","cold-controller","fixture-elf","native-lock","output-parent"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("fixture-sha256","retained-report-sha256","jsonl-cutover-sha256","sqlite-cutover-sha256"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    os.umask(0o077)
    run=a.run.resolve(strict=True)
    require(a.run==run and run.is_dir() and run.stat().st_uid==os.getuid()
            and not run.stat().st_mode&0o077, "only an explicit private retained case run is admissible")
    cutover={"jsonl":a.jsonl_cutover_sha256,"sqlite":a.sqlite_cutover_sha256}
    require(all(re.fullmatch(r"[0-9a-f]{64}", pin) for pin in (a.retained_report_sha256,*cutover.values())),
            "independent retained artifact pins are required")
    report=pinned(run/"verified-reopen.json",a.retained_report_sha256)
    require(report["result"]=="passed" and set(report["cases"])=={"jsonl","sqlite"},"invalid retained witness")
    h=source(a.e0b_controller,E0B)
    cold=source(a.cold_controller,COLD)
    exe=h["elf"](a.fixture_elf,a.fixture_sha256)
    parent=a.output_parent.resolve(strict=True)
    require(parent.is_dir() and parent.stat().st_uid==os.getuid() and not parent.stat().st_mode&0o077
            and not parent.is_relative_to(run),"only a separate private diagnostics root is admissible")
    results={}
    lock=a.native_lock.resolve(strict=True)
    with lock.open("rb") as guard:
        fcntl.flock(guard.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(prefix="e2d3-domain-",dir=parent) as temp:
            for backend in ("jsonl","sqlite"):
                inp,expect,roots,allow_pid,shm=packet(run/backend,report["cases"][backend],backend,cold,cutover[backend])
                cwd,env=h["env_of"](Path(temp),backend)
                path=cwd/"trusted-fixed-head.json"
                raw=canon(inp)
                with path.open("xb") as file:
                    file.write(raw)
                env.update(PROTEUS_TEST_E2D3_ADVANCED_INPUT=str(path),PROTEUS_TEST_E2D3_ADVANCED_INPUT_SHA256=sha(raw))
                before=observe(roots,allow_pid,shm)
                confirmed=h["libtest"](exe,TEST,cwd,env,[MARK])
                require(json.loads(confirmed[MARK])==expect, "Modules returned a different fixed head or canonical state")
                results[backend]=dict(**{k:v for k,v in expect.items() if k not in ("session_id","last_history_turn")},
                                      **unchanged(before,observe(roots,allow_pid,shm),allow_pid,shm),
                                      retained_fixture_only=True)
        h["elf"](exe,a.fixture_sha256)
    print(json.dumps(dict(result="passed",scope="matched-modules-domain-direct-fixed-head",
                          retained_report_sha256=a.retained_report_sha256,fixture_sha256=a.fixture_sha256,
                          core_built_or_run=False,writer_run=False,cases=results),sort_keys=True))


if __name__=="__main__":
    try:
        main()
    except (RuntimeError,ValueError,OSError,KeyError,TypeError) as e:
        raise SystemExit("E2d3 check failed: "+(str(e) if type(e) is RuntimeError else type(e).__name__))
