#!/usr/bin/env python3
"""Historical private lab only. Two independent synthetic SQLite WAL lifecycles."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import select
import sqlite3
import subprocess
import tempfile

LAB_SHA = "5b8dc01a3bad9f2fad0b999745dd9f76e3f2dee2bfe2bf55019c2f4513629a38"
STORE_SHA = "a3a3f23388a87adafcfcbfe0e06c8aafb99e5531f62a6cef75c6a1c7bcd39cd5"
# Deterministic identities previously issued by this historical CLI for the
# synthetic --source test --event test (without --result-artifact).
SCOPE = "e6892199-283a-882f-869c-be3e87d68b98"
B = {
    "log_id": "324d9f5b-2551-8162-a7c0-ccaaffcb618f",
    "execution_id": "9b90320d-e610-894c-8c3d-8dc0e67e4af6",
    "generation": "c28a19ff-c871-89a4-9253-c75cdcbe93ec",
    "admission": {"record_id": "4b2a452b-a44d-8f56-887e-61cba99f43c2",
                  "operation_id": "95ae3517-38f5-8ba1-b654-4534b8ad50d4"},
    "completion": {"record_id": "2209ac5f-b49a-8364-88fa-589c65502c63",
                   "operation_id": "7af9c89c-1336-8438-9d2c-d636df95cec9"}
}
VALUES = {"values": [-12, 7, 7]}
INPUT_SHA = hashlib.sha256(b'{"values":[-12,7,7]}').hexdigest()


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def native(path, pin):
    path = path.resolve(strict=True)
    with path.open("rb") as f:
        need(f.read(4) == b"\x7fELF", "Not a native executable")
    need(digest(path) == pin, "Native fixture SHA-256 mismatch")
    return path


def project(connection):
    head, = connection.execute("SELECT head FROM record_store_identity").fetchone()
    seqs = [x[0] for x in connection.execute("SELECT sequence FROM journal ORDER BY sequence")]
    return (head, seqs)


def sqlite_readonly(db):
    # Normal SQLite live-WAL protocol, never immutable/nolock, no writes/checkpoints.
    return contextlib.closing(sqlite3.connect(
        db.as_uri()+"?mode=ro", uri=True, isolation_level=None, timeout=3))


def fingerprint(root):
    state = {}
    for p in root.rglob("*"):
        name = str(p.relative_to(root))
        if p.is_symlink():
            raise RuntimeError("Unexpected symlink in synthetic event")
        if p.is_dir():
            state[name] = ("dir",)
        else:
            need(p.is_file(), "Unexpected entry in synthetic event")
            state[name] = ("file", p.stat().st_size, digest(p))
    return state


def init_frame(component, slot, module, config, features):
    return {"jsonrpc": "2.0", "id": "h:1:0", "method": "initialize",
            "params": {"protocol_version": "v3", "component_id": component,
                       "exports": [{"slot": slot, "module_id": module, "contract_version": "v1",
                                    "composition": "select_one", "module_config": config,
                                    "host_features": features}]}}


def invoke_frame(slot, module, method, params):
    return {"jsonrpc": "2.0", "id": "h:1:1", "method": method, "params": {
        "export": {"slot": slot, "module_id": module},
        "lineage": {"root_invocation_id": "h:1:1", "parent_invocation_id": None, "depth": 0},
        "params": params}}


@contextlib.contextmanager
def process(argv, cwd, env):
    proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    def rpc(frame):
        proc.stdin.write(json.dumps(frame, separators=(",", ":")).encode()+b"\n")
        proc.stdin.flush()
        need(select.select([proc.stdout], [], [], 5)[0], "Worker timed out")
        line = proc.stdout.readline(65536)
        need(line.endswith(b"\n"), "Missing/oversized worker frame")
        response = json.loads(line)
        need(response.get("id")==frame["id"] and "result" in response and "error" not in response,
             "Unexpected worker response")
        return response["result"]
    try:
        yield rpc
        proc.stdin.close()
        need(proc.wait(timeout=5)==0, "Worker exit failed")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=3)
        proc.stdin.close()
        proc.stdout.close()


def row(version, fact):
    return {"schema": "ExecutionLog/v1", **{k:B[k] for k in ("log_id","execution_id","generation")},
            **B["admission" if version==1 else "completion"], "sequence":version, "fact":fact}


def exercise(lab, store, scratch):
    with tempfile.TemporaryDirectory(prefix="p8-live-wal-",dir=scratch) as t:
        t = Path(t)
        r, compute = t/"state", t/"worker"
        r.mkdir(mode=0o700); compute.mkdir(mode=0o700)
        ev = r/("aggregate-event-"+B["log_id"])
        ev.mkdir(mode=0o700)
        def env(home):
            return {"LC_ALL":"C","PATH":"/usr/bin:/bin","HOME":str(home),"TMPDIR":str(home)}
        with process([lab,"--internal-aggregate-fold"],compute,env(compute)) as rpc:
            manifest = rpc(init_frame("local-aggregate","calculations","fixture",{},["typed_sums"]))
            need(manifest["exports"][0]["module_features"]==["typed_sums"], "Wrong calculator")
            result = rpc(invoke_frame("calculations","fixture","calculation.aggregate",VALUES))
            need(result=={"count":3,"sum":2,"min":-12,"max":7}, "Wrong native fold")
        candidate = {"schema_version":1,"contract":"aggregate/v1","input_sha256":INPUT_SHA,"result":result}
        admission = row(1,{"type":"admitted","implementation":"fold","completion":B["completion"],
                           "input_sha256":INPUT_SHA,"count":3})
        config = {"scope":SCOPE,"format":"sqlite-execution-log/v1","binding":B,
                  "mode":"create_new","admission":admission}
        def show(event):
            return subprocess.run([lab,"--root",r,"--store-worker",store,"--store-format",
                                   "sqlite-execution-log","show","--source","test","--event",event],
                                  cwd=t,env=env(t),stdin=subprocess.DEVNULL,capture_output=True,timeout=8)
        with contextlib.ExitStack() as pinned_context:
            with process([store],ev,{**env(t),"PROTEUS_INTERNAL_RECORD_STORE":"sqlite-execution-log-v1",
                         "PROTEUS_MODULE_MAX_FRAME_BYTES":"8388608"}) as rpc:
                manifest = rpc(init_frame("private-test-store","record_store","sqlite",config,[]))
                need(manifest["exports"][0]["module_id"]=="sqlite","Wrong native store")
                db = ev/"record-store-v1"/SCOPE/B["log_id"]/"records.sqlite"
                wal,shm = map(Path,[str(db)+"-wal",str(db)+"-shm"])
                pinned = pinned_context.enter_context(sqlite_readonly(db))
                pinned.execute("BEGIN")
                need(project(pinned)==(1,[1]),"Pinned transaction did not see admission alone")
                main_pre = (db.stat().st_size,digest(db))
                receipt = rpc(invoke_frame("record_store","sqlite","append_accepted",{
                    "expected_sequence":1,"row":row(2,{"type":"result_accepted",
                    "admission_record":B["admission"]["record_id"],"candidate":candidate})}))
                need(receipt=={"sequence":2,"operation_id":B["completion"]["operation_id"],"accepted":candidate},
                     "Wrong native append receipt")
            # Native writer has exited; only our read-only prior-version snapshot remains.
            need(project(pinned)==(1,[1]),"Prior snapshot advanced")
            with sqlite_readonly(db) as fresh:
                need(project(fresh)==(2,[1,2]),"New SQL reader lost terminal")
            need(wal.stat().st_size>32 and (db.stat().st_size,digest(db))==main_pre,
                 "Terminal not uniquely committed through live WAL")
            baseline = fingerprint(r)
            shm_name = str(shm.relative_to(r)); wal_name = str(wal.relative_to(r))
            need(shm_name in baseline and baseline[shm_name][0]=="file","No coordination sidecar")
            changes = []
            for event in ["test","test","unrelated-event"]:
                prev_index = shm.read_bytes()
                reply = show(event)
                if event=="test":
                    need(reply.returncode==0,"Native read failed")
                    value = json.loads(reply.stdout)
                    need(value["execution_id"]==B["execution_id"] and value["receipt"]==receipt,
                         "Native reader did not return this terminal")
                else:
                    need(reply.returncode!=0 and not reply.stdout,"Unknown event returned data")
                current = fingerprint(r)
                need(current.keys()==baseline.keys(),"Native lookup changed file or directory set")
                need(all(current[k]==v for k,v in baseline.items() if k!=shm_name),
                     "Native lookup altered DB, WAL, lock, an effect file or another entry")
                curr_index = shm.read_bytes()
                need(len(prev_index)==len(curr_index)==baseline[shm_name][1],
                     "Unexpected new or resized SQLite coordination sidecar")
                changes.append(sum(x!=y for x,y in zip(prev_index,curr_index)))
            need(project(pinned)==(1,[1]),"Pinned read snapshot lost")
            with sqlite_readonly(db) as fresh:
                need(project(fresh)==(2,[1,2]),"Persistent journal effects changed")
            return {"writer_exited_before_read":True,"native_fold_result":result,
                    "old_read_snapshot_sequences":[1],"fresh_sequences":[1,2],
                    "native_show_accepted":2,"wrong_event_denied":1,
                    "main_db_bytes":main_pre[0],"main_db_sha256_before_append_through_reads":main_pre[1],
                    "wal_bytes":baseline[wal_name][1],"wal_sha256_unchanged_in_this_pair":baseline[wal_name][2],
                    "all_paths_unchanged":True,"all_non_shm_contents_unchanged":True,
                    "shm_bytes_changed_after_each_cli":changes}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ["lab","store","scratch"]:
        parser.add_argument("--"+n,required=True,type=Path)
    a=parser.parse_args()
    os.umask(0o077)
    lab,store=native(a.lab,LAB_SHA),native(a.store,STORE_SHA)
    scratch=a.scratch.resolve(strict=True)
    need(scratch.is_dir(),"Scratch must exist and be a directory")
    result=[exercise(lab,store,scratch) for _ in range(2)]
    print(json.dumps({"version":1,"scope":"historical-private-native-recordstore-WAL",
                      "lab_sha256":LAB_SHA,"store_sha256":STORE_SHA,
                      "python_inspection_sqlite":sqlite3.sqlite_version,"pairs":result},indent=2))
