#!/usr/bin/env python3
"""Recover a synthetic, committed result after its receipt is not delivered."""
import hashlib, json, os, shutil, sys, tempfile
from pathlib import Path
directory=Path(__file__).resolve().parent.parent/"pr-05f-admission-notice"
assert hashlib.sha256((directory/"process_gate.py").read_bytes()).hexdigest()=="b5ef5483ea62b823a2ee1f20307ce1f96df7dbac47f58a0f5d0c7bbf0d919000"
sys.path.insert(0,str(directory))
from process_gate import Driver, TYPED, calls, canonical, durable_snapshot, filehash, only_host, private, ro_result, sha, snapshot

def main():
    assert len(sys.argv)==10,"CORE CORE_SHA FOLD FOLD_SHA SORTED SORTED_SHA STORE STORE_SHA SCRATCH"
    roles=("host","proteus-lab-aggregate-fold","proteus-lab-aggregate-sorted","store")
    pins={name:(Path(sys.argv[i]).resolve(strict=True),sys.argv[i+1]) for name,i in zip(roles,(1,3,5,7))}
    scratch=Path(sys.argv[9]).resolve(strict=True)
    assert len({p for p,h in pins.values()})==4 and len({h for p,h in pins.values()})==4
    assert all(filehash(p)==h for p,h in pins.values())
    assert shutil.disk_usage(scratch).free>=2**31 and shutil.disk_usage("/tmp").free>=536*2**20+4*2**20
    cases={}
    with tempfile.TemporaryDirectory(dir=scratch,prefix="composed-receipt-") as tmp:
        root=Path(tmp)
        bindir=private(root/"bin")
        for name in roles[:-1]:
            path,digest=pins[name]
            dest=bindir/name
            shutil.copyfile(path,dest)
            dest.chmod(0o555)
            assert filehash(dest)==digest
        for backend,imp in (("jsonl","sorted"),("sqlite","fold")):
            fmt=backend+"-execution-log"
            driver=Driver(bindir/"host",pins["store"][0],bindir,private(root/backend))
            result,events,opened=driver.cli(fmt,drop="commit",imp=imp)
            assert opened==["host","admitted","proteus-lab-aggregate-"+imp,"terminal"],opened
            assert calls(events)==[("create_new","initialize"),("create_new","append_accepted"),("open_existing","initialize"),("open_existing","accepted")]
            assert sum(row["t"]=="physical_H1" for row in events)==1
            assert sum(row["t"]=="physical_H2" for row in events)==1
            lost=[i for i,row in enumerate(events) if row["t"]=="dropped_commit"]
            assert len(lost)==1
            ro_result(events[lost[0]+1:],"verified_accepted")
            receipt=json.loads(result)["receipt"]
            assert receipt["sequence"]==2 and receipt["accepted"]==TYPED and events[lost[0]]["digest"]==sha(canonical(receipt))
            original=durable_snapshot(snapshot(driver.root),fmt)
            for verb in ("show","run"):
                observed,repeat,opened=driver.cli(fmt,verb=verb,imp="sorted" if imp=="fold" else "fold")
                only_host(opened)
                ro_result(repeat,"verified_accepted")
                assert observed==result and durable_snapshot(snapshot(driver.root),fmt)==original
            cases[backend]={"selected_fixture":imp,"confirmed_physical_admission_and_result":True,"cold_and_reconciled_receipt_sha256":sha(result),"duplicates_no_fixture_open":True}
        assert all(filehash(bindir/name)==pins[name][1] for name in roles[:-1])
    assert all(filehash(p)==h for p,h in pins.values())
    print(json.dumps({"binaries":{name:digest for name,(p,digest) in pins.items()},"cases":cases},indent=2,sort_keys=True))

if __name__=="__main__":
    main()
