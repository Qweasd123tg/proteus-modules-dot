#!/usr/bin/env python3
"""Guard matrix against the private PR10h read-only compatibility worker.

The only mutation requests are well-formed probes against independent synthetic
test data. Original journals, model binaries and tool runners cannot be mounted
inside the adapter. No requests go to a live application or a network.
"""
import argparse
import base64
from contextlib import closing
import copy
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import sqlite3
import subprocess
import time
import uuid

ID = uuid.UUID("74ad6b40-a8b3-41e0-a834-01e44c20ae41")
def uid(k): return str(uuid.uuid5(ID,k))
def encode(x): return json.dumps(x,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
def sha(x): return hashlib.sha256(x).hexdigest()
def digest(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def save(path,data):
    with path.open("xb") as f: f.write(data)

COMMON=["/usr/bin/bwrap","--die-with-parent","--dev","/dev","--proc","/proc"]
def read_only_args(folder, db, receipt, adapter, stage, receipt_sha):
    return COMMON+["--ro-bind","/usr","/usr","--symlink","usr/lib","/lib",
          "--symlink","usr/lib64","/lib64","--symlink","usr/bin","/bin",
          "--tmpfs","/tmp","--ro-bind",str(db.parent),"/carrier","--ro-bind",str(receipt.parent),"/trust",
          "--bind",str(folder),"/scratch","--ro-bind",str(adapter),"/compat_storage.py",
          "--ro-bind",str(stage),"/stage","--chdir","/scratch/workspace","--clearenv","--",
          "/usr/bin/python3","-B","/compat_storage.py","/stage",f"/carrier/{db.name}",f"/trust/{receipt.name}", receipt_sha,
          "/scratch/config","/scratch/workspace","/scratch/config/session"]

def input_frame(seq, method, params):
    return dict(jsonrpc="2.0",id=f"h:9:{seq}",method=method,params=params)

def init():
    return input_frame(0,"initialize",dict(protocol_version="v3",component_id="archive-readonly",
        exports=[dict(slot="session_storage",module_id="archive-readonly",contract_version="v2",
                      composition="select_one",module_config={},host_features=[])]))

class Peer:
    def __init__(self, process, logfile):
        self.process=process
        self.log=logfile
        self.sequence=0
        self.buffer=bytearray()
    def call(self,operation=None,**params):
        if operation is None:
            frame=init()
        else:
            self.sequence+=1
            frame=input_frame(self.sequence,"execute",dict(
                export=dict(slot="session_storage",module_id="archive-readonly"),
                lineage=dict(root_invocation_id=f"h:9:{self.sequence}",parent_invocation_id=None,depth=0),
                params=dict(operation=operation,**params)))
        self.process.stdin.write(encode(frame)+b"\n")
        self.process.stdin.flush()
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            delim=self.buffer.find(b"\n")
            if delim>=0:
                text=bytes(self.buffer[:delim]); del self.buffer[:delim+1]
                r=json.loads(text)
                assert r["jsonrpc"]=="2.0" and r["id"]==frame["id"]
                self.log.write(encode({"request":frame,"response":r})+b"\n")
                self.log.flush()
                return r
            if not select.select([self.process.stdout],[],[],max(0,deadline-time.monotonic()))[0]:
                break
            data=os.read(self.process.stdout.fileno(),65536)
            assert data, "adapter exited before a correlated reply; inspect adapter log"
            self.buffer.extend(data)
            assert len(self.buffer)<=4*1024*1024
        raise TimeoutError(f"waiting for synthetic request {operation!r}")

def rpc_ok(resp):
    assert "error" not in resp and "result" in resp,resp
    return resp["result"]

def rpc_denied(resp, expected=None):
    assert "result" not in resp and resp["error"]["code"]==-32000,resp
    assert expected is None or expected in resp["error"]["message"],resp
    return resp["error"]["message"]

def scratch(area):
    logical=area/"logical"
    logical.mkdir(mode=0o700)
    for n in ("config","workspace","config/session"): (logical/n).mkdir(mode=0o700)
    return logical

def mutation_probes(session,snapshot):
    lease=dict(session=session,token=uid("unused-lease"),generation=uid("unused-generation"))
    blob=b"isolated synthetic probe"
    model_read=dict(lease=lease,thread_id=uid("fixture-thread"),turn_id=uid("fixture-turn"))
    return [
      ("acquire_writer",dict(session=session)),
      ("release_writer",dict(lease=lease)), ("hibernate_writer",dict(lease=lease)),
      ("create",dict(config_root="/scratch/config",workspace_path="/scratch/workspace",
                     session_id=uid("guard-must-not-create"),parent_session_id=None)),
      ("resume",dict(lease=lease)), ("read_execution_state",dict(lease=lease)),
      ("read_committed_turn",model_read), ("read_writer_model_context_before_turn",dict(lease=lease,turn_id=model_read["turn_id"])),
      ("commit",dict(commit=dict(lease=lease,operation_id=uid("no-commit"),expected=snapshot["revision"],
                  timestamp_ms=0,attribution=dict(execution_id=None,thread_id=None,turn_id=None),
                  entry=dict(kind="history_mutated",payload=dict(previous_revision=snapshot["revision"]["history_revision"],
                        new_revision=snapshot["revision"]["history_revision"]+1,mutation="replace",messages=[],
                        compaction=None,tool_results=[]))))),
      ("compare_exchange_metadata",dict(lease=lease,operation_id=uid("no-meta"),key="qa-probe",
                                        expected_etag=None,value={"probe":"must not write"})),
      ("put_blob",dict(lease=lease,operation_id=uid("no-attachment"),data_base64=base64.b64encode(blob).decode(),
                       expected={"sha256":sha(blob),"bytes":len(blob)})),
      ("delete",dict(lease=lease,operation_id=uid("no-delete"))),
    ]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("adapter","stage","export","work"):
        p.add_argument("--"+k, required=True, type=Path)
    for k in ("adapter-sha","stage-sha","export-sha"):
        p.add_argument("--"+k, required=True)
    a=p.parse_args()
    pins={}
    for k in ("adapter","stage","export"):
        path=getattr(a,k).resolve(strict=True)
        hash_=getattr(a,k+"_sha")
        assert digest(path)==hash_,k
        setattr(a,k,path)
        pins[k]=hash_
    a.work=a.work.resolve()
    a.work.mkdir(mode=0o700)
    assert shutil.disk_usage(a.work).free>=2**31
    assert shutil.disk_usage("/tmp").free>=562036736
    original=json.loads(a.export.read_bytes())
    assert original["compatibility_archive_version"]==1 and original["manifest"]["legacy_records_included"] is True
    assert original["manifest"]["complete_session"] is False and len(original["rows"])>=3

    def create_stage(area, source):
        carrier,trust=area/"carrier",area/"trust"
        carrier.mkdir(mode=0o700); trust.mkdir(mode=0o700)
        db,receipt=carrier/"snapshot.sqlite",trust/"receipt.json"
        ids=[uid("readonly-guard/"+k) for k in ("scope","log","incarnation")]
        b=COMMON+["--ro-bind","/","/","--bind",str(carrier),str(carrier),
                  "--bind",str(trust),str(trust),"--clearenv","--",a.stage,
                  "write",db,*ids,digest(source),source,receipt]
        written=subprocess.run(b,stdin=subprocess.DEVNULL,capture_output=True,timeout=8)
        assert written.returncode==0,(written.returncode,written.stderr)
        assert json.loads(written.stdout)==json.loads(receipt.read_bytes())
        return db,receipt

    positive=a.work/"positive"; positive.mkdir(mode=0o700)
    db,receipt=create_stage(positive,a.export)
    side_effects=scratch(positive)
    args=read_only_args(side_effects,db,receipt,a.adapter,a.stage,digest(receipt))
    db_hash=digest(db)
    receipt_hash=digest(receipt)
    expected_session=original["manifest"]["session_id"]
    denied,other={},{}

    with (positive/"wire.jsonl").open("xb") as frames, (positive/"adapter.stderr").open("xb") as stderr:
        with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,
                              bufsize=0,start_new_session=True) as proc:
            try:
                peer=Peer(proc,frames)
                m=rpc_ok(peer.call())
                assert m["component_id"]=="archive-readonly" and m["protocol_version"]=="v3"
                assert len(m["exports"])==1 and m["exports"][0]["slot"]=="session_storage"
                assert m["exports"][0]["contract_version"]=="v2"
                assert m["exports"][0]["module_id"]=="archive-readonly"
                desc=rpc_ok(peer.call("open",path="/scratch/config/session"))
                assert desc["result"]=="session"
                session=desc["descriptor"]["session"]
                assert session["session_id"]==expected_session
                assert rpc_ok(peer.call("describe",session=session))==desc
                snapshot=rpc_ok(peer.call("open_snapshot",session=session))["snapshot"]
                baseline=rpc_ok(peer.call("read_records",snapshot=snapshot,after_seq=0,limit=1024))
                assert baseline["result"]=="records" and baseline["page"]["next_after_seq"] is None
                assert baseline["page"]["records"]==[r["legacy_record"] for r in original["rows"]]
                assert snapshot["revision"]==dict(session_seq=original["manifest"]["source_last_seq"],
                                                  history_revision=original["manifest"]["source_history_revision"])
                for op,params in mutation_probes(session,snapshot):
                    denied[op]=rpc_denied(peer.call(op,**params),"read-only archive refuses operation")
                # This route deliberately degrades to a cache miss and empty
                # write ACK; we must not interpret ACK as a stored artifact.
                cache=dict(session=session,key="probe-cache",source=snapshot)
                assert rpc_ok(peer.call("read_cache",**cache))==dict(result="metadata",document=None)
                discard=rpc_ok(peer.call("write_cache",**cache,value={"qa":"do-not-store"}))
                assert discard==dict(result="cache_written",etag=None)
                assert rpc_ok(peer.call("read_cache",**cache))==dict(result="metadata",document=None)
                other["unknown_session"]=rpc_denied(peer.call("describe",session=session | {"session_id":uid("foreign")}),"foreign archive locator")
                other["unknown_path"]=rpc_denied(peer.call("open",path="/scratch/unknown"),"foreign archive display path")
                other["unknown_snapshot"]=rpc_denied(peer.call("read_records",snapshot=snapshot|{"snapshot_id":"foreign"},after_seq=0,limit=1),"unknown archive snapshot")
                other["oversize_page"]=rpc_denied(peer.call("read_records",snapshot=snapshot,after_seq=0,limit=1025),"invalid archive page boundaries")
                final=rpc_ok(peer.call("read_records",snapshot=snapshot,after_seq=0,limit=1024))
                assert final==baseline
                assert rpc_ok(peer.call("release_snapshot",snapshot=snapshot))["result"]=="done"
                other["released_snapshot"]=rpc_denied(peer.call("read_records",snapshot=snapshot,after_seq=0,limit=1),"unknown archive snapshot")
                proc.stdin.close()
                assert proc.wait(timeout=4)==0
            finally:
                if proc.poll() is None:
                    proc.kill(); proc.wait(timeout=4)
    assert digest(db)==db_hash and digest(receipt)==receipt_hash
    assert sorted(str(x.relative_to(side_effects)) for x in side_effects.rglob("*"))==["config","config/session","workspace"]
    assert sorted(x.name for x in db.parent.iterdir())==["snapshot.sqlite"]

    def abort(area,source_db,source_receipt,receipt_sha,expected):
        area.mkdir(mode=0o700,exist_ok=True)
        logical=scratch(area)
        res=subprocess.run(read_only_args(logical,source_db,source_receipt,a.adapter,a.stage,receipt_sha),
                           input=encode(init())+b"\n",capture_output=True,timeout=8)
        save(area/"startup.stderr",res.stderr)
        save(area/"startup.stdout",res.stdout)
        # Matching expected failures plus an empty protocol response avoids
        # silently passing a broken setup or one that presents partial history.
        assert res.returncode>0 and not res.stdout and expected in res.stderr,(area,res)
        assert sorted(str(x.relative_to(logical)) for x in logical.rglob("*"))==["config","config/session","workspace"]

    negative={}
    def failcase(label,db_arg,receipt_arg,pin,diagnostic):
        abort(a.work/label,db_arg,receipt_arg,pin,diagnostic)
        negative[label]="rejected before protocol initialization"

    failcase("missing-stage",db.with_name("missing.sqlite"),receipt,receipt_hash,b"No such file or directory")
    failcase("missing-receipt",db,receipt.with_name("missing.json"),receipt_hash,b"No such file or directory")
    failcase("wrong-receipt-sha",db,receipt,sha(b"incorrect receipt pin"),b"independent receipt digest mismatch")

    bad_directory=a.work/"modified-carrier"
    bad_directory.mkdir(mode=0o700)
    bad_db=bad_directory/db.name
    shutil.copyfile(db,bad_db)
    with closing(sqlite3.connect(bad_db.as_uri()+"?mode=rw",uri=True)) as c:
        payload,=c.execute("SELECT payload FROM journal WHERE sequence=2").fetchone()
        assert c.execute("UPDATE journal SET payload=? WHERE sequence=2",(payload+b" ",)).rowcount==1
        c.commit()
    before=digest(bad_db)
    inspect=subprocess.run(COMMON+["--ro-bind","/","/","--clearenv","--",a.stage,"verify",bad_db,receipt],
                           stdin=subprocess.DEVNULL,capture_output=True,timeout=8)
    assert inspect.returncode==1 and not inspect.stdout and b"content seal mismatch" in inspect.stderr
    failcase("corrupt-stage-payload",bad_db,receipt,receipt_hash,b"non-zero exit status")
    assert digest(bad_db)==before

    # Both manually adjusted handoffs were always synthetic and are expected
    # negative control input, never an old-source export or a release artifact.
    for mode in ("omitted-legacy-row","mismatched-legacy-record"):
        area=a.work/mode; area.mkdir(mode=0o700)
        malformed=copy.deepcopy(original)
        if mode=="omitted-legacy-row":
            del malformed["rows"][1]["legacy_record"]
        else:
            malformed["rows"][1]["legacy_record"]["timestamp_ms"]+=1
        inp=area/"invalid-synthetic-export.json"
        save(inp,encode(malformed)+b"\n")
        negative_db,negative_receipt=create_stage(area,inp)
        negative_digest=digest(negative_db)
        abort(area,negative_db,negative_receipt,digest(negative_receipt),b"legacy")
        assert digest(negative_db)==negative_digest
        negative[mode]="valid physical carrier rejected; no protocol response"

    assert digest(db)==db_hash and digest(receipt)==receipt_hash
    assert all(digest(getattr(a,k))==v for k,v in pins.items())
    result=dict(schema="proteus-pr10h-readonly-guard/v0",pins=pins,synthetic_only=True,
                direct_native_contract_version="session_storage/v2",denied=denied,
                rejected_unknown_inputs=sorted(other),cache_ack_has_no_etag=True,cache_remained_absent=True,
                initially_readable_rows=len(baseline["page"]["records"]),records_unchanged_after_probes=True,
                read_only_mount_had_no_original_or_provider=True,scratch_workspace_effects=0,
                negative_boots=negative,stages_and_receipts_unchanged=True,scope="offline read component only")
    save(a.work/"result.json",encode(result)+b"\n"); print(json.dumps(result,indent=2))
if __name__=="__main__":main()
