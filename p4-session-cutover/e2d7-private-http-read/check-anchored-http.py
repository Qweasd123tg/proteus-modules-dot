#!/usr/bin/env python3
"""Inspect E2d7's private, loopback, immutable HTTP path on retained E2d6 synthetic slots."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import selectors
import shutil
import signal
import stat
import subprocess
import tempfile
from types import FunctionType
from urllib.parse import urlencode

E2D6 = "6fa9fc510fdc93f250a3c8d7039d4070208bd9adcb46c0de91f6a3343d61a426"
T_HTTP = "app_server::startup::saved_owner::e2d6_native::saved_anchored_first_http"
DONE = b"E2D7_HTTP_DONE="
FLOOR = 2 << 30


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pinned(path, digest):
    path = path.resolve(strict=True)
    need(re.fullmatch("[0-9a-f]{64}", digest) and sha(path.read_bytes()) == digest,
         "prior controller differs from the source pin")
    return runpy.run_path(str(path))


def rebind(fn, **scope):
    return FunctionType(fn.__code__, dict(fn.__globals__, **scope), fn.__name__, fn.__defaults__, fn.__closure__)


def sessions_window(req, case, state, terminal):
    alias = case["retired"]["session_dir"]
    sid = case["retired"]["session"]["session_id"]
    cwd = case["init"]["workspace"]
    query = "?" + urlencode({"session_dir":alias})
    conv = state["conversation"]
    messages = conv["messages"]
    revision = terminal["current"]["history_revision"]
    need(conv["revision"] == terminal["current"], "oracle revision is inconsistent")

    boot = req("GET", "/bootstrap")
    need(boot == dict(cwd=cwd, session_dir=alias), "changed bootstrap alias/workspace")
    rows = req("GET", "/sessions")
    need(len(rows) == 1 and rows[0]["session_dir"] == alias and rows[0]["session_id"] == sid
         and rows[0]["workspace_path"] == cwd and rows[0]["message_count"] == len(messages)
         and rows[0]["activity"]["status"] == "idle", "unexpected fixed session roster")
    # This is a read-only reattach to the already selected alias, not a new turn.
    command_id = "e2d7-fixture-reattach"
    reply = req("POST", "/resume", dict(id=command_id, session_dir=alias))
    need(reply["id"] == command_id and reply["type"] == "response" and reply["ok"] is True
         and reply.get("error") is None, "exact reattach failed")
    opened = reply["output"]
    need(opened["session_dir"] == alias and opened["workspace_path"] == cwd
         and opened["activity"]["status"] == "idle", "changed reattached session")
    history = req("GET", "/history"+query)
    need(len(history) == len(messages), "missing or duplicate published rows")
    for row, msg in zip(history, messages):
        need(row["message_id"] == msg["id"] and row["role"] == msg["role"].lower()
             and row["streaming"] is False and row["text"] == msg["parts"][0]["payload"]["Text"]["text"],
             "public history differs from independent row identity, role or text")
    view = req("GET", "/conversation"+query)
    need(view["source"]["session_id"] == sid and view["source"]["revision"] == revision
         and view["projection"] == "conversation" and view["conversation"] == dict(
             messages=messages, revision=revision, model_context=conv["model_context"]),
         "canonical conversation or fixed-head attribution differs from original")
    return boot, rows, reply, history, view


def run_http(c, exe, cwd, env, case, state, terminal):
    token = secrets.token_hex(32)
    env = dict(env, PROTEUS_E2B_HTTP_TOKEN=token)
    # Keep pinned E2c1 readiness/parser mechanics; only the libtest prefix changes.
    ready = rebind(c["readiness_line"], T_HTTP=T_HTTP)
    pump = rebind(c["pump_native"], readiness_line=ready)
    args = [exe, "--exact", T_HTTP, "--ignored", "--nocapture", "--test-threads=1"]
    with subprocess.Popen(args,cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,bufsize=0,start_new_session=True) as proc, selectors.DefaultSelector() as poll:
        try:
            poll.register(proc.stdout,selectors.EVENT_READ,"out")
            poll.register(proc.stderr,selectors.EVENT_READ,"err")
            out,err = bytearray(),bytearray()
            port = pump(poll,35,out,err,True)  # validates exact 127.0.0.1 and fixed origin shape
            need(c["request"](port,"GET","/bootstrap")[0] == 401,"tokenless bootstrap not rejected")
            def ok(method, path, data=None):
                code,v = c["request"](port,method,path,token,data)
                need(code == 200,"protected exact read failed")
                return v
            a = sessions_window(ok,case,state,terminal)
            other = "?" + urlencode({"session_dir":case["sibling"]["session_dir"]})
            need(c["request"](port,"GET","/conversation"+other,token)[0] in (400,404),
                 "reader exposed a different source session")
            need(sessions_window(ok,case,state,terminal) == a,"repeating the read changed the view")
            proc.stdin.write(b"stop\n")
            proc.stdin.close()
            pump(poll,12,out,err,False)
            proc.wait(timeout=3)
            lines=bytes(out).splitlines()
            markers=[line.partition(DONE)[2] for line in lines if DONE in line]
            need(proc.returncode == 0 and sum(ready(line) is not None for line in lines) == 1
                 and bytes(out).count(b"running 1 test") == 1
                 and bytes(out).count(b"test result: ok. 1 passed; 0 failed; 0 ignored;") == 1
                 and markers == [b"true"],"unexpected native readiness, completion or shutdown")
            return dict(protected_reads=10, canonical_messages=len(state["conversation"]["messages"]),
                        cold_core_process=True, token_required=True, other_alias_hidden=True,
                        same_exact_uuid_alias=True, repeated_window_equal=True, send_requests_issued=0)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGKILL)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("case-parent","e0b-controller","e2c1-controller","e2d3-controller","e2d6-controller",
                 "core-elf","worker-elf","native-lock","prior-read-proof"):
        parser.add_argument("--"+name,type=Path,required=True)
    for name in ("core-sha256","worker-sha256","prior-read-proof-sha256"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    os.umask(0o077)
    w=pinned(args.e2d6_controller,E2D6)
    h=pinned(args.e0b_controller,w["E0B"])
    c=pinned(args.e2c1_controller,w["E2C1"])
    d=pinned(args.e2d3_controller,w["E2D3"])
    core=h["elf"](args.core_elf,args.core_sha256)
    worker=h["elf"](args.worker_elf,args.worker_sha256)
    need(core!=worker,"the two independent native binaries must differ")
    base=args.case_parent.resolve(strict=True)
    need(base==args.case_parent and base.parent==Path("/tmp") and base.name.startswith("e2d6-matched-read-")
         and base.is_dir() and base.stat().st_uid==os.getuid() and stat.S_IMODE(base.stat().st_mode)==0o700,
         "expected exact prior protected synthetic case directory")
    need(shutil.disk_usage(base).free > FLOOR+(32<<20), "insufficient sterile scratch room")
    prior_raw=d["read"](args.prior_read_proof.resolve(strict=True),1<<20)
    need(sha(prior_raw)==args.prior_read_proof_sha256,"unmatched earlier native proof")
    prior=json.loads(prior_raw)
    need(prior["worker_sha256"]==args.worker_sha256 and set(prior["cases"])=={"jsonl","sqlite"},
         "earlier native proof and new worker do not match")
    results={}
    with args.native_lock.open("rb") as lock, tempfile.TemporaryDirectory(prefix="e2d7-http-",
                                                                          dir=base.parent) as sterile:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for backend in ("jsonl","sqlite"):
            lane=w["private_child"](str(base/backend),base)
            rawcase=d["read"](lane/"case.json",64<<10)
            rawgold=d["read"](lane/"oracle.json",1<<20)
            case,gold=json.loads(rawcase),json.loads(rawgold)
            worker_cwd=w["private_child"](str(lane/"matched-worker"),lane)
            profile=c["profile_bytes"](worker,worker_cwd,backend,"flat")
            proof=prior["cases"][backend]
            need(proof["worker_reads"]==2 and proof["whole_reply_matches"] is True
                 and proof["independently_pinned_profile"] is True and proof["durable_inodes_and_bytes_unchanged"] is True
                 and proof["state_sha256"]==sha(w["canon"](gold["state"])), "oracle differs from prior native result")
            parent=w["private_child"](str(lane/"producer"),lane)
            tmproot=w["private_child"](str(parent/"tmp"),parent)
            roots,slots=w["inspect_roots"](d,case,tmproot,backend,profile,case["init"]["profile"]["effective_sha256"])
            _,expected,physical=w["expected_response"](d,case,gold,roots,slots)
            locks={slots["retired"].parent/("."+slots["retired"].name+".write.lock")}
            shm=physical/"conversation.sqlite-shm"
            before=d["observe"](roots,locks,shm)
            cwd,env=h["env_of"](Path(sterile),backend)
            env.update(PROTEUS_E2D6_CASE_JSON=w["canon"](case).decode(),PROTEUS_E2D6_CASE_ROOT=str(tmproot),
                       PROTEUS_E2B_WORKER_ELF=str(worker),PROTEUS_E2B_WORKER_CWD=str(worker_cwd))
            outcome=run_http(c,core,cwd,env,case,expected["state"],expected["terminal"])
            delta=d["unchanged"](before,d["observe"](roots,locks,shm),locks,shm)
            need(not list(worker_cwd.iterdir()) and d["read"](lane/"case.json")==rawcase
                 and d["read"](lane/"oracle.json")==rawgold,"fixture inputs or worker CWD changed")
            results[backend]={**outcome,**delta}
    print(json.dumps(dict(scope="private native Core fixture; matched non-test storage worker; no Desktop or ordinary launch",
                          core_sha256=args.core_sha256, worker_sha256=args.worker_sha256, cases=results),
                     sort_keys=True))


if __name__=="__main__":
    main()
