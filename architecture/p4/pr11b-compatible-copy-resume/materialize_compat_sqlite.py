#!/usr/bin/env python3
"""Text-only test bridge: sealed typed rows -> fresh stock schema21 SQLite, no donor access."""
import argparse, hashlib, json, os, sqlite3, subprocess, uuid
from contextlib import closing
from pathlib import Path

EXTRACTOR_SHA = "30fa038240ffe350f9b0c172890db407002f4a20ed98e757a3d960397948d0d9"
JOURNAL = """CREATE TABLE journal (
                sequence INTEGER PRIMARY KEY CHECK(sequence>0), record_id TEXT UNIQUE NOT NULL, payload BLOB NOT NULL
            )"""
IDENTITY = """CREATE TABLE journal_identity (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), schema_version INTEGER NOT NULL, session_id TEXT NOT NULL
            )"""
def encode(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def sha(v):
    return hashlib.sha256(v).hexdigest()
def write(p,b):
    with p.open("xb") as f:
        f.write(b);f.flush();os.fsync(f.fileno())
def fsync_dir(p):
    fd=os.open(p,os.O_DIRECTORY|os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)
def absolute(p,exists=True):
    return p.is_absolute() and p.resolve(strict=exists)==p
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("extractor","db","receipt","workspace","virtual-session","session"):
        p.add_argument("--"+k,required=True,type=Path)
    p.add_argument("--receipt-sha",required=True)
    a=p.parse_args()
    assert all(absolute(x) and x.is_file() for x in (a.extractor,a.db,a.receipt))
    assert absolute(a.session,False) and a.session.parent.is_dir() and not a.session.exists()
    assert a.workspace.is_absolute() and a.virtual_session.is_absolute()
    r=a.receipt.read_bytes(); assert len(r)<=1<<20 and sha(r)==a.receipt_sha
    assert sha(a.extractor.read_bytes())==EXTRACTOR_SHA
    x=subprocess.run([str(a.extractor),"extract",str(a.db),str(a.receipt)],capture_output=True,check=True,timeout=20,stdin=subprocess.DEVNULL).stdout
    assert len(x)<=17<<20 and a.receipt.read_bytes()==r
    x=json.loads(x); m=x["manifest"]
    assert m==json.loads(r)["source_manifest"]
    assert m["complete_session"] is False and m["legacy_records_included"] is True and m["images"]==[]
    sid=m["session_id"]
    slot=f"{uuid.UUID(sid).int % 10_000_000_000:010d}"
    key=str(a.workspace).strip("/").replace("/","|")
    assert a.virtual_session.name==a.session.name==slot and a.virtual_session.parent.name==a.session.parent.name==key
    assert a.virtual_session.parent.parent.name=="sessions"
    originals=[]; tags=[]; ids=set()
    for i, row in enumerate(x["rows"],1):
        old=row["legacy_record"]
        assert old["schema_version"]==21 and old["session_id"]==sid and old["session_seq"]==i
        rid=old["record_id"]; assert rid not in ids and str(uuid.UUID(rid))==rid; ids.add(rid)
        assert all(row[k]==old[k] for k in ("record_id","session_seq","session_id","execution_id","thread_id","turn_id","timestamp_ms"))
        data=encode(old); tag=sha(data)
        assert tag==row["source_record_sha256"]
        originals.append((i,rid,data)); tags.append(tag)
    assert len(originals)==m["source_last_seq"]==m["row_count"] and sha("".join(tags).encode())==m["typed_records_sha256"]
    control=a.session.parent/("."+slot+".storage-control.json")
    assert not control.exists(), "fresh ownership only"
    a.session.mkdir(mode=0o700)
    db=a.session/"journal.sqlite"
    write(db,b"")
    with closing(sqlite3.connect(db)) as c:
        c.execute("PRAGMA journal_mode=DELETE")
        c.execute("PRAGMA synchronous=FULL")
        c.execute("BEGIN IMMEDIATE")
        c.execute(IDENTITY); c.execute(JOURNAL)
        c.execute("INSERT INTO journal_identity VALUES(1,21,?)",(sid,))
        c.executemany("INSERT INTO journal VALUES(?,?,?)", originals)
        c.commit()
        assert c.execute("PRAGMA quick_check").fetchall()==[("ok",)]
        assert c.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()==originals
    with db.open("rb") as f:os.fsync(f.fileno())
    os.chmod(db,0o600)
    write(a.session/"session.json",encode({"schema_version":4,"session_id":sid,
                    "workspace_path":str(a.workspace),"journal_schema_version":21}))
    # A fresh stock writer generation in an isolated test path, not a production activation.
    write(control,encode({"generation":str(uuid.uuid4()),"incarnation":None,"deleted":False,"deletes":{}}))
    fsync_dir(a.session);fsync_dir(a.session.parent)
    print(json.dumps({"session_id":sid,"source_last_seq":len(originals),
          "history_revision":m["source_history_revision"],"typed_records_sha256":m["typed_records_sha256"],
          "metadata_preserved":False,"activated":False,"exit_scope":"text_only_compatible_fixture"}))
if __name__=="__main__":
    main()
