#!/usr/bin/env python3
"""Observe strict old-binary compatibility only after the native E2d4 fixture publishes V2."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import subprocess
import tempfile
from uuid import UUID

HELPER = "8bc0ffcc43cd0ec5d23ca7f334bf8e82b6dc553ca4281abf559551f826c9e09b"
OLD = "8cede456d227a9f78550a44cb1d3d31b4c59530916811f5d34c503e46aaa68ce"
TEST = "service::handoff::audit::tests::e2d4_anchor::anchor_is_visible_before_first_finish_and_verified_after_close"
FIELD = "E2D4_ANCHOR_CASE="
LIMIT = 1 << 20
FLOOR = 2 << 30


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(path, cap=16 << 20):
    need(path.resolve(strict=True) == path, "unexpected fixture path resolution")
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb", buffering=0) as f:
        m = os.fstat(f.fileno())
        need(stat.S_ISREG(m.st_mode) and m.st_nlink == 1 and m.st_uid == os.getuid()
             and m.st_size <= cap, "not an owned bounded regular fixture file")
        parts = []
        total = 0
        while total <= cap:
            part = f.read(min(65536, cap + 1 - total))
            if not part:
                break
            total += len(part)
            parts.append(part)
        raw = b"".join(parts)
    need(len(raw) == m.st_size, "fixture changed during snapshot")
    return raw


def id_(s):
    u = UUID(s)
    need(u.int and str(u) == s, "invalid fixture identity")
    return s


def digest(s):
    return isinstance(s,str) and re.fullmatch(r"[0-9a-f]{64}",s)


def produce(h, exe, base, backend):
    cwd, env = h["env_of"](base, "native-compose")
    env.update(PROTEUS_TEST_E2D4_BACKEND=backend, PROTEUS_TEST_E2D4_EXPORT="1")
    # This exact composed test is nonignored; the old helper runs ignored
    # witnesses only, so preserve the same narrow collection shape here.
    child = subprocess.run([exe,"--exact",TEST,"--nocapture","--test-threads=1"], cwd=cwd,env=env,
                           stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60)
    need(child.returncode==0 and len(child.stdout)<LIMIT, "composed E2d4 fixture failed")
    lines = child.stdout.decode().splitlines()
    need(lines.count("running 1 test")==1 and
         sum(line.startswith("test result: ok. 1 passed; 0 failed; 0 ignored;") for line in lines)==1,
         "expected one exact composed E2d4 witness")
    cases = [line.partition(FIELD)[2] for line in lines if FIELD in line]
    need(len(cases)==1, "expected a single completed anchor report")
    case=json.loads(cases[0])
    need(set(case)=={"backend","retired","sibling","control_path","expected_first_terminal"}
         and case["backend"]==backend,"invalid composed anchor envelope")
    return case,Path(env["TMPDIR"])


def validate(h, case, root):
    rows={}
    for key in ("retired","sibling"):
        item=case[key]
        need(set(item)=={"session","session_dir"} and set(item["session"])=={"session_id","key"},
             "unexpected stock descriptor fields")
        loc=item["session"]
        id_(loc["session_id"])
        p=h["owned_dir"](item["session_dir"],root)
        slot=json.loads(loc["key"])
        need(slot["version"]==1 and slot["path"]==str(p) and re.fullmatch(r"[0-9]{10}",p.name),
             "descriptor does not identify its physical source slot")
        ws=h["owned_dir"](slot["workspace"],root)
        config=h["owned_dir"](str(p.parent.parent.parent),root)
        need(config.parent==ws.parent==root and p.parent.parent==config/"sessions" and ws!=config,
             "stock fixture roots not independently isolated")
        rows[key]=(p, ws, config, loc)
    retired, sibling=rows["retired"],rows["sibling"]
    need(retired[0]!=sibling[0] and retired[0].parent==sibling[0].parent and
         retired[1:3]==sibling[1:3] and retired[3]["session_id"]!=sibling[3]["session_id"],
         "aliases do not identify distinct stock sessions")
    p,ws,config,session=retired
    path=p.parent/f".{p.name}.storage-control.json"
    need(str(path)==case["control_path"],"reported marker is not the exact donor Control")
    raw=read(path,LIMIT)
    control=json.loads(raw)
    owner=control["ownership"]
    need(set(owner)=={"kind","owner","expected_first_terminal"} and owner["kind"]=="conversation_committed_v2",
         "native fixture did not publish the strict V2 control shape")
    prior=owner["owner"]
    need(prior["donor"]==session and prior["workspace"]==str(ws) and
         digest(prior["effective_profile_sha256"]) and digest(prior["profile_sha256"]),
         "nested owner is not bound to the retained original selection")
    profile=Path(prior["profile_path"])
    need(profile.parent==config and sha(read(profile,LIMIT))==prior["profile_sha256"], "selected profile differs")
    receiving=h["owned_dir"](prior["receiver_root"],root)
    need(receiving.parent==root and receiving not in (ws,config),"receiver is not isolated")
    slot=receiving/id_(prior["receiver_scope"])/id_(prior["receiver_log"])
    id_(prior["receiver_generation"])
    need(h["owned_dir"](str(slot),receiving)==slot and (slot/"conversation.sqlite").is_file(),
         "expected owned receiver not finalized")
    term=owner["expected_first_terminal"]
    base=prior["receiver_base_revision"]
    need(set(term)=={"owner","predecessor","current","record_sha256","body_sha256"}
         and set(term["owner"])=={"opened_id","execution_id","terminal_operation_id"}
         and len({id_(i) for i in term["owner"].values()})==3
         and type(base) is int and base==prior["donor_revision"]["history_revision"]
         and term["predecessor"]==dict(session_seq=0,history_revision=base)
         and term["current"]==dict(session_seq=1,history_revision=base+1)
         and digest(term["record_sha256"]) and digest(term["body_sha256"])
         and term==case["expected_first_terminal"], "stored expectation differs from composed finish")
    return sha(raw),term["current"]


def inventory(root):
    result={}
    for p in sorted(root.rglob("*")):
        s=p.lstat()
        meta=(s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink)
        result[str(p.relative_to(root))]=(meta,None if stat.S_ISDIR(s.st_mode) else sha(read(p)))
    return result


def run(h, fixture, worker, base, backend):
    case, root=produce(h,fixture,base,backend)
    control_sha,revision=validate(h,case,root)
    before=inventory(root)
    with h["worker"](worker,base,"old-ordinary",backend) as conn:
        bad=conn.call("execute",{"operation":"open","path":case["retired"]["session_dir"]})
        err=bad.get("error",{})
        msg=err.get("message","")
        need("result" not in bad and err.get("code")==-32000 and "unknown variant" in msg
             and "conversation_committed_v2" in msg, "old worker did not reject specifically the unsupported V2 marker")
        sibling=case["sibling"]
        result=conn.call("execute",{"operation":"open","path":sibling["session_dir"]}).get("result",{})
        need(result.get("result")=="session" and result["descriptor"]["session"]==sibling["session"] and
             result["descriptor"]["local_path"]==sibling["session_dir"],"old worker lost ordinary sibling identity")
    need(inventory(root)==before,"compatibility probe changed source, control, stage, or receiver")
    return dict(backend=backend,v2_control_sha256=control_sha,first_terminal_revision=revision,
                actual_composed_precommit_and_finish_test=True,old_v2_rejected=True,
                old_sibling_descriptor_open=True,inventory_unchanged_by_old_reader=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("e0b-controller","fixture-elf","old-stock-elf","native-lock","output-parent"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--fixture-sha256",required=True)
    a=p.parse_args()
    os.umask(0o077)
    name=a.e0b_controller.resolve(strict=True)
    need(sha(read(name,LIMIT))==HELPER,"wrong E0b compatibility helper")
    h=runpy.run_path(str(name))
    fixture=h["elf"](a.fixture_elf,a.fixture_sha256)
    old=h["elf"](a.old_stock_elf,OLD)
    need(fixture!=old,"native test and real old worker must be separate")
    lock=a.native_lock.resolve(strict=True)
    parent=a.output_parent.resolve(strict=True)
    need(parent.is_dir() and parent.stat().st_uid==os.getuid() and not parent.stat().st_mode&0o077,
         "must use a private fixture output parent")
    with lock.open("rb") as f:
        fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(dir=parent,prefix="e2d4-compat-") as tmp:
            rows={}
            for backend in ("jsonl","sqlite"):
                need(all(shutil.disk_usage(x).free>=FLOOR for x in (parent,lock.parent)),"stand below disk floor")
                try:
                    rows[backend]=run(h,fixture,old,h["mkdir"](Path(tmp)/backend),backend)
                except RuntimeError as error:
                    raise RuntimeError(f"{backend}: {error}") from error
        h["elf"](fixture,a.fixture_sha256)
        h["elf"](old,OLD)
    print(json.dumps(dict(result="passed",scope="synthetic-e2d4-physical-anchor-and-old-ordinary-read-compatibility",
                          fixture_sha256=a.fixture_sha256,old_worker_sha256=OLD,cases=rows,
                          ordinary_core_desktop=False,canonical_chat_reconstruction=False),sort_keys=True))


if __name__=="__main__":
    try:
        main()
    except (RuntimeError,ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        raise SystemExit("E2d4 compatibility check failed: " + (str(exc) if type(exc) is RuntimeError else type(exc).__name__))
