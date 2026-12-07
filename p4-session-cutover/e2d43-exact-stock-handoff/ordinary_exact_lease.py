#!/usr/bin/env python3
"""Real CLI stock-lease predecessor control, not a migrated/installed product witness."""
import argparse
from contextlib import contextmanager
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import subprocess
import tempfile
import time
from urllib.parse import urlencode
import uuid

SMOKE = "45326c4cc388c66466866cb9c0924c655e18c9877641eee61f533a7f43f098ec"

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def own_children():
    lib=ctypes.CDLL(None,use_errno=True)
    if lib.prctl(36,1,0,0,0)!=0:  # Linux PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(),"cannot observe adopted children")

def reaped():
    end=time.monotonic()+5
    while True:
        try:
            pid,_=os.waitpid(-1,os.WNOHANG)
        except ChildProcessError:
            return
        if pid==0:
            require(time.monotonic()<end,"stock child still running")
            time.sleep(.02)

def fingerprint(slot, backend, live=False):
    journal = "journal.jsonl" if backend == "jsonl" else "journal.sqlite"
    allow = ["session.json", journal]
    if backend == "sqlite" and live:
        allow.append(journal+"-wal")
    f = [slot / name for name in allow]
    require(all(p.is_file() for p in f[:2]), "missing identity or stock journal")
    require(all(p.is_file() and p.resolve(strict=True) == p for p in f if p.exists()),"nonregular journal")
    return {p.name: digest(p) for p in f if p.exists()}

def command(core, cfg, work, token, target):
    select = ["--new-session"] if target is None else ["--resume-session", target[0], "--expect-session-id", target[1]]
    return [core, "--config", cfg, "--cwd", work, *select, "server", "http", "--host", "127.0.0.1",
            "--port", "0", "--token", token, "--ready-stdout"]

@contextmanager
def launch(s, root, env, cfg, work, core, target=None):
    token=secrets.token_hex(32)
    argv=command(core,cfg,work,token,target)
    with tempfile.TemporaryFile(dir=root) as out, tempfile.TemporaryFile(dir=root) as err:
        child=subprocess.Popen(argv,cwd=work,env=env,stdin=subprocess.DEVNULL,
                  stdout=out,stderr=err,start_new_session=True)
        try:
            end=time.monotonic()+15
            while (port := s["ready_port"](s["capture"](out))) is None:
                if child.poll() is not None or time.monotonic() > end:
                    detail=s["capture"](err)[-1800:].replace(token,"<test-http-token>")
                    raise RuntimeError(f"exact/stock startup did not become ready (exit {child.returncode}): {detail}")
                time.sleep(.02)
            yield port, token, child.pid
            reply=s["request"](port,token,"/shutdown",{"id":"e2d43-control-stop"})
            require(reply.get("ok") is True and child.wait(timeout=7)==0,"unclean stock exit")
        finally:
            s["reap_on_error"](child)

def snapshot(req, app, slot, expected=None):
    port,token,_pid=app
    require(req(port,token,"/bootstrap")["session_dir"]==str(slot),"handle is not exact slot")
    got=req(port,token,"/conversation?"+urlencode({"session_dir":str(slot)}))
    sid=got["source"]["session_id"]
    require(str(uuid.UUID(sid))==sid and uuid.UUID(sid).int!=0,"not a durable saved UUID")
    if expected is not None:
        require(sid==expected,"selected the wrong UUID")
    return sid, got["conversation"]["messages"]

def send(req, app, slot, label):
    return req(*app[:2],"/send",{"id":"e2d43-"+label,"text":label,"session_dir":str(slot)})

def appended(old,new,text):
    require(new[:-2]==old and len(new)==len(old)+2 and [m["role"] for m in new[-2:]]==["User","Assistant"],
            "missing/appended duplicate rows")
    u,a=(m["parts"][0]["payload"]["Text"]["text"] for m in new[-2:])
    require(u==text and a.startswith("Fake final answer.") and "tools=0" in a,"wrong persisted text")

def scenario(s,root,backend,core,storage,reference):
    req=s["request"]
    work=s["directory"](root/"workspace")
    env=s["bare_env"](root)
    cfg=s["directory"](root/"config")/"profile.json"
    s["write_profile"](cfg,work,storage,reference,backend)
    config=json.loads(cfg.read_text())
    config["modules"].update(workflow="coding.single_loop",context="simple",policy="allow_all")
    config["components"]["e2d36-local-reference"]["exports"].update(
      workflow={"coding.single_loop":{}},context={"simple":{}},policy={"allow_all":{}})
    cfg.write_text(json.dumps(config))
    profile_sha=digest(cfg)
    pids=set()
    def track(app):
        require(app[-1] not in pids,"same PID reused during witness")
        pids.add(app[-1])

    def seed(label):
        with launch(s,root,env,cfg,work,core) as app:
            track(app)
            slot=Path(req(*app[:2],"/bootstrap")["session_dir"])
            require(slot.resolve()==slot and slot.is_relative_to(cfg.parent/"sessions")
                    and not slot.exists(),"not an isolated new stock chat")
            require(send(req,app,slot,label).get("ok") is True,"stock seed failed")
            sid,rows=snapshot(req,app,slot)
            appended([],rows,label)
            require(slot.is_dir(),"stock slot not persisted")
        reaped()
        return slot,sid,rows

    target,sid,original=seed("original")
    neighbor,other_id,neighbor_rows=seed("neighbor")
    require(target!=neighbor and sid!=other_id and target.parent==neighbor.parent,"not distinct sibling chats")
    slots_before=sorted(p.name for p in target.parent.iterdir() if p.is_dir())
    identity=(target.stat().st_dev,target.stat().st_ino)
    neighbor_before=fingerprint(neighbor,backend)
    wrong_token=secrets.token_hex(32)
    incoming=fingerprint(target,backend)
    bad=s["probe"]("stock stale UUID",command(core,cfg,work,wrong_token,(target,other_id)),root,env)
    reaped()
    diag=bad["stderr"].replace(wrong_token,"<test-http-token>")
    require(bad["exit"]>0 and s["ready_port"](bad["stdout"]) is None
            and re.search(r"saved chat no longer matches the selected session id",diag,re.I),
            f"wrong UUID wasn't rejected before readiness: {diag[-650:]}")
    require(fingerprint(target,backend)==incoming,"wrong startup changed donor")
    require(fingerprint(neighbor,backend)==neighbor_before,"wrong startup changed neighboring chat")

    with launch(s,root,env,cfg,work,core,(target,sid)) as owner:
        track(owner)
        require(snapshot(req,owner,target,sid)[1]==original,"lost original history")
        require(send(req,owner,target,"lease-owner").get("ok") is True,"ordinary holder write failed")
        owned=snapshot(req,owner,target,sid)[1]
        appended(original,owned,"lease-owner")
        live=fingerprint(target,backend,live=True)
        with launch(s,root,env,cfg,work,core,(target,sid)) as contender:
            track(contender)
            require(snapshot(req,contender,target,sid)[1]==owned,"could not read via separate exact process")
            busy=send(req,contender,target,"must-not-write")
            lock=target.parent/f".{target.name}.write.lock"
            blocked=re.search(r"session already has an active writer in another process \(pid=(\d+)\); lock: "
                              +re.escape(str(lock))+r"(?=:|$)",busy.get("error") or "")
            require(busy.get("ok") is False and busy.get("output") is None and blocked is not None,
                    f"missing physical busy rejection: {busy!r}")
            owner_worker=int(blocked[1])
            proc=Path("/proc")/str(owner_worker)
            ppid=re.search(r"^PPid:\s+(\d+)$",(proc/"status").read_text(),re.M)
            require(ppid and int(ppid[1])==owner[2] and (proc/"exe").samefile(storage),
                    "observed writer lock does not belong to the pinned stock worker")
        require(snapshot(req,owner,target,sid)[1]==owned,"rejected writer changed target history")
        require(fingerprint(target,backend,live=True)==live,"rejected writer changed stock journal or WAL")
        require(fingerprint(neighbor,backend)==neighbor_before,"contender changed neighbor")
    reaped()
    require(not proc.exists(),"original stock worker PID still present")
    with launch(s,root,env,cfg,work,core,(target,sid)) as fresh:
        track(fresh)
        require(snapshot(req,fresh,target,sid)[1]==owned,"old holder exited before all writes settled")
        require(send(req,fresh,target,"post-exit").get("ok") is True,"new writer failed after old Core exit")
        final=snapshot(req,fresh,target,sid)[1]
        appended(owned,final,"post-exit")
    reaped()
    with launch(s,root,env,cfg,work,core,(target,sid)) as reader:
        track(reader)
        require(snapshot(req,reader,target,sid)[1]==final,"post-exit successor write not durable")
    reaped()
    require(identity==(target.stat().st_dev,target.stat().st_ino),"same UUID selected a replaced directory")
    require(fingerprint(neighbor,backend)==neighbor_before and len(neighbor_rows)==2,"neighbor history changed")
    require(slots_before==sorted(p.name for p in target.parent.iterdir() if p.is_dir()),"fallback created another chat")
    require(digest(cfg)==profile_sha,"controller mutated profile")
    return dict(backend=backend, successful_core_processes=len(pids), stale_uuid_refused_before_ready=True,
        rejected_concurrent_writer_with_unchanged_live_journal=True, busy_pid_verified_as_pinned_stock_worker=True,
        owner_and_worker_reaped_before_successor=True, successor_written_after_clean_exit=True,
        history=[2,4,6], same_directory_inode=True, neighbor_identity_and_journal_unchanged=True,
        scope="ordinary stock; no explicit enrollment, no migrated writer")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("smoke",type=Path)
    p.add_argument("core",type=Path)
    p.add_argument("storage",type=Path)
    p.add_argument("reference",type=Path)
    p.add_argument("--core-sha256",required=True)
    p.add_argument("--storage-sha256",required=True)
    a=p.parse_args()
    os.umask(0o077)
    smoke=a.smoke.resolve(strict=True)
    require(digest(smoke)==SMOKE,"unrecognized ordinary smoke helpers")
    s=runpy.run_path(str(smoke))
    core,storage,reference=(s["pinned_elf"](f,sha) for f,sha in
        ((a.core,a.core_sha256),(a.storage,a.storage_sha256),(a.reference,s["REFERENCE_SHA"])))
    own_children()
    with tempfile.TemporaryDirectory(prefix="proteus-e2d43-ordinary-lease-",dir="/tmp") as td:
        for b in ("jsonl","sqlite"):
            result=scenario(s,s["directory"](Path(td)/b),b,core,storage,reference)
            print("E2D43_ORDINARY_LEASE="+json.dumps(result,sort_keys=True),flush=True)

if __name__=="__main__":
    main()
