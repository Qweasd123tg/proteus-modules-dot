#!/usr/bin/env python3
"""Probe synthetic damaged logs; never writes to existing user data."""
import argparse, json, os, shutil, sqlite3, tempfile
from pathlib import Path

from gate_base import digest, durable, mkdir, need, physical, result, snapshot
from verify_05l_fixed import call, CONFLICT, NEW

def probe(h,w,k,base):
    payload=mkdir(base/"state")
    home=mkdir(base/"home")
    exe=mkdir(base/"exe")/"host"
    shutil.copy2(h,exe)
    exe.chmod(0o700)
    seed=call(exe,w,payload,home,k,"seed",base,epipe=True)
    need(seed["code"]>0 and seed["opens"]==["host","before_worker"] and "Broken pipe" in seed["stderr"],
         "did not produce genuine H1 without provider")
    result(seed["protocol"],("initialize",),bridged=True)
    path,_,rows=physical(payload,k)
    need(len(rows)==1,"wanted single durable admission")
    inode=path.stat().st_ino
    if k=="jsonl":
        with path.open("ab") as f:
            f.write(b'{"synthetic_truncated_terminal":')
            f.flush();os.fsync(f.fileno())
    else:
        with sqlite3.connect(str(path)) as db:
            need(db.execute("UPDATE record_store_identity SET head=2 WHERE singleton=1 AND head=1").rowcount==1,
                 "test fixture head did not change")
            db.commit()
        db.close()
    before=durable(snapshot(payload))
    rec=call(exe,w,payload,home,k,"mismatch-after-damage",base,values=NEW)
    need(rec["code"]>0 and not rec["stdout"] and rec["opens"]==["host","before_worker"]
         and CONFLICT not in rec["stderr"],"damaged prefix was reported as ordinary input conflict or replay")
    trace=rec["protocol"]
    useful=rec["stderr"]+"\n"+(trace["stderr"] or "")+"\n"+json.dumps(trace["frames"])
    if k=="jsonl":
        need("suffix missing or unconfirmed" in useful,"unrelated JSONL rejection")
    else:
        need(any(x in useful for x in ("head","prefix","identity")),"unrelated SQLite rejection")
    need(path.stat().st_ino==inode and durable(snapshot(payload))==before,
         "failed reading repaired the damaged journal")
    return {"bound_retry_failed_without_compute":True,"ordinary_conflict_not_reported":True,
            "durable_damage_not_repaired":True}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for r in ("core","worker","scratch"):
        p.add_argument("--"+r,required=True,type=Path)
    for r in ("core-sha","worker-sha"):
        p.add_argument("--"+r,required=True)
    a=p.parse_args()
    h,w=a.core.resolve(strict=True),a.worker.resolve(strict=True)
    need(digest(h)==a.core_sha and digest(w)==a.worker_sha,"binary seal mismatch")
    need(shutil.disk_usage(a.scratch).free>=2**31+20*1024**2,"scratch guard")
    with tempfile.TemporaryDirectory(prefix="proteus-h1-test-damaged-",dir=a.scratch) as d:
        p=Path(d)
        checks={k:probe(h,w,k,mkdir(p/k)) for k in ("jsonl","sqlite")}
    need(digest(h)==a.core_sha and digest(w)==a.worker_sha,"binary seal changed")
    print(json.dumps({"scope":"private synthetic fixture", "checked":checks},sort_keys=True))
if __name__=="__main__":main()
