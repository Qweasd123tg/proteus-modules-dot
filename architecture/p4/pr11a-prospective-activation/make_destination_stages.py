"""Seed two private prospective SQLite receipts from explicitly pinned synthetic PR05e donors."""
import argparse
import hashlib
import json
import shutil
import subprocess as sp
from pathlib import Path

TOOLS = {
    "exporter": "6b73d5a5ecaa0df5118f2a66742aa0d847b41ceb10d5ab61b63cad5539832f73",
    "old_worker": "0e7f508f3695a9c76d10da707ffa7d3520aa563910214ec09d8fbe4fae029686",
    "stage": "30fa038240ffe350f9b0c172890db407002f4a20ed98e757a3d960397948d0d9",
}
JOURNALS = {
    "jsonl": ("d45c2049-7959-43c9-9b43-35c27312eb82","5156367234","2a8998f74e92ae0904ffa1be48b0cb94531a23cefe894e42702c96fc95fa5ac4"),
    "sqlite": ("fe70bb6c-1386-4407-be22-2b869edeb4ee","9445632238","0fbd767201516ed0d8d10062f0a6196d034ea345ebb47ca8049ba07d7277ea94"),
}

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def run(args):
    return sp.run(args, stdin=sp.DEVNULL, capture_output=True, check=True, timeout=30).stdout

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in (*TOOLS,"donor","run"):
        p.add_argument("--"+k.replace("_","-"),required=True,type=Path)
    a=p.parse_args()
    for x in vars(a).values():
        assert x.is_absolute() and x.resolve()==x
    for k,expected in TOOLS.items():
        assert sha(getattr(a,k))==expected,k
    assert not a.run.exists() and not a.run.is_relative_to(a.donor) and not a.donor.is_relative_to(a.run)
    a.run.mkdir(mode=0o700)
    verify=[]
    for backend,(sid,slot,pin) in JOURNALS.items():
        [p]=list((a.donor/f"http-{backend}"/"sessions").glob("*/"+slot+"/session.json"))
        source=p.parent
        journal=source/("journal."+backend)
        assert sha(journal)==pin
        assert not any((source/("journal.sqlite"+x)).exists() for x in ("-wal","-shm","-journal"))
        d=a.run/backend
        d.mkdir(mode=0o700)
        if backend=="sqlite":
            # A stock readonly SQLite worker may need *empty* WAL/SHM lock files.
            # Preserve source attribution and put those files only in a private copy.
            parent=d/"shape"/"sessions"/source.parent.name
            shutil.copytree(source.parent,parent)
            local=parent/slot
        else:
            local=source
        export=d/"export.json"
        process=["bwrap","--die-with-parent","--ro-bind","/","/","--dev","/dev","--proc","/proc",
                 "--bind",str(d),str(d),"--chdir",str(d),"--clearenv","--","/usr/bin/env",
                 "PATH=/usr/bin","HOME="+str(d),"TMPDIR="+str(d),str(a.exporter),backend,str(a.old_worker),
                 str(local),"--stage-compatibility-archive",str(export)]
        report=json.loads(run(process))
        assert sha(journal)==pin==sha(local/journal.name)
        local_wal=local/"journal.sqlite-wal"
        assert not local_wal.exists() or local_wal.stat().st_size==0
        obj=json.loads(export.read_bytes())
        assert obj["manifest"]["session_id"]==sid and obj["manifest"]["legacy_records_included"] is True
        assert len(obj["rows"])==16 and obj["manifest"]["source_history_revision"]==4
        assert report["typed_records_sha256"]==obj["manifest"]["typed_records_sha256"]
        dest=d/"stage.sqlite"
        receipt=d/"receipt.json"
        run([str(a.stage),"write",str(dest),"68d85660-a6f6-443f-8e42-a59607162af1",sid,
             "288144f0-370f-4167-b5d3-6190af341190",sha(export),str(export),str(receipt)])
        seal=json.loads(run([str(a.stage),"verify",str(dest),str(receipt)]))
        assert seal["rows"]==16 and seal["complete_session"] is False
        verify.append(dict(backend=backend,source_seq=16,source_history_rev=4,
                           source_typed_records_sha256=report["typed_records_sha256"],
                           externally_pinned_receipt_sha256=sha(receipt), stage_seal_sha256=seal["seal_sha256"]))
    print(json.dumps(verify,indent=2))

if __name__=="__main__":
    main()
