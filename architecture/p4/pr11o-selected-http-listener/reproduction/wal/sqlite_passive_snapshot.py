#!/usr/bin/env python3
"""Independent read-only SQLite oracle for an exited synthetic Conversation fixture.

Retains only metadata/hashes, never journal text. Use after writer exit and
checkpoint. A nonempty rollback journal or WAL is an error, not ignored state.
An unchanged receipt compares physical and canonical proof; it does not show
whether a transport sent/retried a call or a process restarted.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import uuid

MAX_BODY=16<<20
SCHEMA="sqlite-conversation-attempt/v1"
HEX=re.compile(r"[0-9a-f]{64}\Z")


def need(value,msg):
    if not value:
        raise ValueError(msg)


def raw_id(v):
    o=uuid.UUID(v)
    need(o.int and str(o)==v,"unexpected physical UUID")
    return o.bytes


def number(v):
    need(type(v) is int and 0<=v<2**63,"invalid physical signed/negative number")
    return v.to_bytes(8,"big")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def byte_sha(value):
    return hashlib.sha256(value).hexdigest()


def exact_json(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()


def safe_db(p):
    need(p==p.resolve(strict=True) and p.is_file() and p.name=="conversation.sqlite",
         "immutable canonical test DB required")
    need(0<p.stat().st_size<=32<<20,"not a bounded synthetic DB")
    for suffix in ("-wal","-journal","-shm"):
        s=p.with_name(p.name+suffix)
        need(not s.is_symlink(),"foreign SQLite sidecar symlink")
        if s.exists():
            need(s.is_file() and (suffix=="-shm" or s.stat().st_size==0),
                 "live/uncheckpointed state; do not use immutable inspection")


def observe(db):
    safe_db(db)
    fsha=sha(db)
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro&immutable=1",uri=True,timeout=1)) as r:
        r.execute("PRAGMA trusted_schema=OFF")
        need(r.execute("PRAGMA quick_check").fetchall()==[("ok",)] and
             r.execute("PRAGMA foreign_key_check").fetchall()==[],"invalid quiescent SQLite fixture")
        need({t for t, in r.execute("SELECT name FROM main.sqlite_master WHERE type='table'")}==
             {"journal","conversation_head","conversation_open","conversation_fact"},"wrong selected schema")
        [head]=r.execute("SELECT singleton,format,scope,log_id,session_id,generation,base_history_revision,base_seal_sha256,sequence,history_revision FROM conversation_head").fetchall()
        opens=r.execute("SELECT previous_seq,opened_id,execution_id,terminal_id,previous_rev,payload,fact_count,fact_bytes FROM conversation_open ORDER BY previous_seq LIMIT 5").fetchall()
        facts=r.execute("SELECT fact_id,open_seq,ordinal,payload FROM conversation_fact ORDER BY open_seq,ordinal LIMIT 33").fetchall()
        terminals=r.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence LIMIT 5").fetchall()
    safe_db(db)
    need(fsha==sha(db),"read-only snapshot changed or another writer touched original bytes")
    singleton,fmt,scope,log_id,session,generation,base,seal,seq,rev=head
    need((singleton,fmt)==(1,SCHEMA) and HEX.fullmatch(seal) and
         (db.parent.parent.name,db.parent.name)==(scope,log_id),"foreign physical binding/slot")
    need(len(terminals)==seq<=4 and len(opens) in (seq,seq+1) and len(opens)<=4 and len(facts)<=32,
         "fixture outside bounded ordered shape")
    ids=set()
    def unique(value):
        need(value not in ids,"reused owned record/operation ID")
        ids.add(value)
        return raw_id(value)
    fixed=fmt.encode()+b"".join(raw_id(x) for x in (scope,log_id,session,generation))
    def row_hash(step,key,old,new,body):
        return hashlib.sha256(fixed+raw_id(key)+number(base)+seal.encode()+
                              number(step)+number(old)+number(new)+body).digest()
    out=[]
    prior=base
    for idx,r in enumerate(opens):
        b,oid,eid,tid,old,wrapped,count,nbytes=r
        need((b,old)==(idx,prior),"opening not bound to expected predecessor")
        owner=b"".join(unique(x) for x in (oid,eid,tid))
        def owned(blob,ordinal,key):
            need(isinstance(blob,bytes) and 32<len(blob)<=MAX_BODY,"invalid synthetic owned bytes")
            body=blob[32:]
            h=hashlib.sha256(b"ConversationOwned/v1"+owner+row_hash(b,key,old,ordinal,body)).digest()
            need(h==blob[:32],"owned digest mismatch")
            return dict(record_sha256=h.hex(),frame_sha256=byte_sha(blob),body_sha256=byte_sha(body),body_bytes=len(body))
        selected=[(k,ordinal,v) for k,parent,ordinal,v in facts if parent==b]
        need(len(selected)==count and sum(len(v) for _,_,v in selected)==nbytes,"wrong owned fact budget")
        captured=[]
        for j,(k,ordinal,v) in enumerate(selected,1):
            need(j==ordinal,"discontinuous fact ordinal")
            unique(k)
            captured.append(dict(id=k,ordinal=j,**owned(v,j,k)))
        turn=dict(expected={"session_seq":b,"history_revision":old},
                  owner={"opened_id":oid,"execution_id":eid,"terminal_operation_id":tid},
                  opening=owned(wrapped,0,oid),facts=captured,terminal=None)
        if idx<seq:
            ts,key,v=terminals[idx]
            need(ts==b+1 and key==tid and isinstance(v,bytes) and 48<len(v)<=MAX_BODY,
                 "foreign or malformed terminal row")
            then=int.from_bytes(v[8:16],"big")
            record_blob=v[48:]
            need(v[:8]==number(old) and then-old in (0,1) and
                 v[16:48]==row_hash(ts,key,old,then,record_blob),"terminal receipt seal mismatch")
            e=json.loads(record_blob)
            need(set(e)=={"body","body_sha256"} and e["body_sha256"]==byte_sha(exact_json(e["body"])),
                 "typed terminal envelope digest mismatch")
            turn["terminal"]=dict(session_seq=ts,history_revision=then,record_sha256=v[16:48].hex(),
                typed_body_sha256=e["body_sha256"],opaque_payload_sha256=byte_sha(record_blob),frame_sha256=byte_sha(v),
                payload_bytes=len(record_blob),record_id=key)
            prior=then
        out.append(turn)
    need(prior==rev and sum(len(x["facts"]) for x in out)==len(facts),"orphan facts/incorrect head")
    receipt=dict(schema=SCHEMA,scope=scope,log_id=log_id,session_id=session,generation=generation,
                 base_history_revision=base,base_seal_sha256=seal,head={"session_seq":seq,"history_revision":rev},
                 ordered_attempts=out)
    return dict(database_file_sha256=fsha,canonical_physical_rows_sha256=byte_sha(exact_json(receipt)),
                immutable_read_only=True,**receipt)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--database",type=Path,required=True)
    p.add_argument("--expected-db-sha")
    p.add_argument("--unchanged-from",type=Path)
    p.add_argument("--unchanged-receipt-sha")
    a=p.parse_args()
    proof=observe(a.database)
    if a.expected_db_sha:
        need(proof["database_file_sha256"]==a.expected_db_sha,"fixture DB no longer matches before state")
    if a.unchanged_from:
        need(a.unchanged_from==a.unchanged_from.resolve(strict=True) and HEX.fullmatch(a.unchanged_receipt_sha or "")
             and sha(a.unchanged_from)==a.unchanged_receipt_sha,"unsafe/mismatched independent baseline proof")
        old=json.loads(a.unchanged_from.read_bytes())
        need(old==proof,"physical Cow/SQLite fixture changed despite rejected transport operation")
    print(json.dumps(proof,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
