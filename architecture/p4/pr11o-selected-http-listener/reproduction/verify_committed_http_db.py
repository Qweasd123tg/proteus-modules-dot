"""Read-only black-box check of a finished synthetic one-Turn Conversation SQLite artifact.

Independent verifier: no Core or adapter import, no HTTP or model call, no
recovery mutation. Use only on an exited fixture's checkpointed private DB;
nonempty WAL is rejected, never silently skipped via immutable SQLite.
"""
import argparse
from contextlib import closing
import hashlib
import json
import re
import sqlite3
from pathlib import Path
import uuid

FORMAT=b"sqlite-conversation-attempt/v1"
FRAME_MAX=16<<20
HEX=re.compile(r"[0-9a-f]{64}\Z")
FIVE=["context_request_recorded","context_response_recorded","model_request_recorded","model_response_recorded","checkpoint"]


def require(ok,msg):
    if not ok:
        raise AssertionError(msg)


def uid(text):
    p=uuid.UUID(text)
    require(p.int!=0 and str(p)==text,"noncanonical materialized UUID")
    return p.bytes


def b64(n):
    require(type(n)==int and n>=0,"negative boundary")
    return n.to_bytes(8,"big")


def file_sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def pair(v):
    return (v["session_seq"],v["history_revision"])


def decode(data):
    require(len(data)<=FRAME_MAX,"unsupported fixture payload length")
    def unique(pairs):
        out=dict(pairs)
        require(len(out)==len(pairs),"duplicate journal JSON member")
        return out
    return json.loads(data,object_pairs_hook=unique)


def canonical_json(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def text(m,role):
    require(m["role"]==role and m["parts"],"unexpected canonical history role or empty message")
    uid(m["id"])
    ids=[]
    parts=[]
    for part in m["parts"]:
        require(part["scope"]=="conversation" and set(part["payload"])=={"Text"},"fixture must remain plain canonical conversation text")
        ids.append(part["part_id"]);uid(part["part_id"])
        parts.append(part["payload"]["Text"]["text"])
    require(len(ids)==len(set(ids)),"duplicate part ID")
    return "".join(parts)


def existing_db(db):
    require(db==db.resolve(strict=True) and db.name=="conversation.sqlite" and db.is_file() and not db.is_symlink(),
            "canonical private conversation.sqlite required")
    # An old read-only SQLite process can leave a SHM lock table even with
    # zero WAL bytes; SHM itself contains no committed journal payload.
    shm=db.with_name(db.name+"-shm")
    require(not shm.exists() or shm.is_file() and not shm.is_symlink(),"unexpected SHM type")
    for suffix in ("-journal","-wal"):
        side=db.with_name(db.name+suffix)
        require(not side.exists() or side.is_file() and not side.is_symlink() and side.stat().st_size==0,"not a quiescent checkpointed fixture")


def verify(a):
    db=a.database
    existing_db(db)
    before=file_sha(db)
    native=None
    native_sha=None
    if a.http_receipt:
        receipt=a.http_receipt
        require(receipt==receipt.resolve(strict=True) and receipt.is_file(),"canonical completed HTTP receipt required")
        native_sha=file_sha(receipt)
        if a.expect_receipt_sha is not None:
            require(native_sha==a.expect_receipt_sha,"wrong independently pinned HTTP receipt")
        native=decode(receipt.read_bytes())
        flags=("one_ordinary_send","wrong_locator_and_override_refused_before_append","separate_cold_read",
               "stock_default_unchanged","typed_output_redaction_preserved","exact_cold_history_matches")
        require(all(native.get(flag) is True for flag in flags),"native route acceptance not recorded")
        require(native["appended_messages"]==2 and native["live_history_revision"]==a.base_rev+1 and pair(native["birth_boundary"])==(0,a.base_rev),
                "native route changed scope or revision")
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro&immutable=1",uri=True,timeout=1)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        require(conn.execute("PRAGMA quick_check").fetchall()==[("ok",)],"database integrity")
        require(conn.execute("PRAGMA foreign_key_check").fetchall()==[],"unexpected attempt fact references")
        tables={name for name, in conn.execute("SELECT name FROM main.sqlite_master WHERE type='table'")}
        require(tables=={"journal","conversation_head","conversation_open","conversation_fact"},
                "unexpected schema or alternate legacy writer present")
        [head]=conn.execute("SELECT singleton,format,scope,log_id,session_id,generation,base_history_revision,base_seal_sha256,sequence,history_revision FROM conversation_head").fetchall()
        [ob]=conn.execute("SELECT previous_seq,opened_id,execution_id,terminal_id,previous_rev,payload,fact_count,fact_bytes FROM conversation_open").fetchall()
        [terminal]=conn.execute("SELECT sequence,record_id,payload FROM journal").fetchall()
        facts=conn.execute("SELECT fact_id,open_seq,ordinal,payload FROM conversation_fact ORDER BY open_seq,ordinal").fetchall()
    singleton,fmt,scope,log_id,session,generation,base,seal,head_seq,head_rev=head
    require((singleton,fmt,base,head_seq,head_rev)==(1,FORMAT.decode(),a.base_rev,1,a.base_rev+1) and HEX.fullmatch(seal),
            "persisted session binding or revision differs")
    if native is not None:
        require(tuple(native[k] for k in ("scope","log_id","session_id","generation","base_seal_sha256"))==(scope,log_id,session,generation,seal),
                "native receipt and physical identity mismatch")
    if a.expect_session is not None: require(session==a.expect_session,"foreign session")
    if a.expect_base_seal is not None: require(seal==a.expect_base_seal,"foreign base seal")
    require(db.parent.name==log_id and db.parent.parent.name==scope,"logical slot and database binding disagree")

    def row_sha(seq,row_id,old,new,blob):
        return hashlib.sha256(FORMAT+b"".join(uid(x) for x in (scope,log_id,session,generation,row_id))+
                              b64(base)+seal.encode()+b64(seq)+b64(old)+b64(new)+blob).digest()

    prev,opened_id,execution_id,terminal_id,prev_rev,packed_open,count,total_bytes=ob
    require((prev,prev_rev)==(0,base) and len({opened_id,execution_id,terminal_id})==3,"unexpected opening identity")
    if native is not None:
        require(tuple(native[k] for k in ("opened_id","execution_id","terminal_operation_id"))==(opened_id,execution_id,terminal_id),
                "physical opening owner differs from HTTP witness")
    owner_bytes=b"".join(uid(x) for x in (opened_id,execution_id,terminal_id))
    def unpack(blob,n,record_id):
        require(isinstance(blob,bytes) and 32<len(blob)<=FRAME_MAX,"unexpected owned frame shape")
        body=blob[32:]
        want=hashlib.sha256(b"ConversationOwned/v1"+owner_bytes+row_sha(prev,record_id,prev_rev,n,body)).digest()
        require(blob[:32]==want,"owned durable record digest mismatch")
        return decode(body)
    opening=unpack(packed_open,0,opened_id)
    require(set(opening)=={"binding","input","opened","version"} and opening["version"]==1 and
            opening["opened"]["kind"]=="turn_opened","missing strict typed opening")
    owner=opening["binding"]
    require(owner["opened_record_id"]==opened_id and owner["operation_id"]==terminal_id and
            owner["attribution"]["execution_id"]==execution_id and owner["attribution"]["agent"]["session_id"]==session,
            "typed opening attribution differs from physical owner")
    uid(owner["attribution"]["agent"]["thread_id"]);uid(owner["attribution"]["agent"]["turn_id"])
    require(opening["opened"]["payload"]["base_history_revision"]==base,"old input expected boundary differs")
    require(text(opening["input"],"User")==a.expect_input and opening["opened"]["payload"]["task"]["text"]==a.expect_input,
            "persisted input differs from intended single HTTP send")

    require(count==len(facts) and total_bytes==sum(len(blob) for _,_,_,blob in facts),"opening fact count/byte boundary differs")
    fact_ids=set((opened_id,execution_id,terminal_id))
    ordered=[]
    checkpoint=None
    response_messages=None
    for n,(fact_id,parent,ordinal,payload) in enumerate(facts,1):
        require(parent==prev and ordinal==n and fact_id not in fact_ids,"non-contiguous facts, retries or record identity collision")
        fact_ids.add(fact_id)
        v=unpack(payload,ordinal,fact_id)
        if v["kind"]=="journal":
            require(set(v)=={"entry","kind"} and v["entry"]["kind"] in set(FIVE)|{"model_message_recorded"},"unsupported durable journal fact")
            ordered.append(v["entry"]["kind"])
            if v["entry"]["kind"]=="model_response_recorded":
                outcome=v["entry"]["payload"]["outcome"]
                require(response_messages is None and outcome["status"]=="response" and not outcome["response"]["tool_calls"],
                        "unexpected model completion or tool call")
                response_messages=outcome["response"]["messages"]
        elif v["kind"]=="checkpoint":
            require(checkpoint is None and set(v)=={"messages","kind"},"duplicate or bad checkpoint fact")
            checkpoint=v["messages"]
            ordered.append(v["kind"])
        else:
            raise AssertionError("unknown fact")
    kinds=FIVE.copy()
    streaming=a.streaming or native is not None and "model_message_recorded" in native["cold_fact_kinds"]
    if streaming:
        kinds.insert(3,"model_message_recorded")
    require(ordered==kinds and checkpoint and len(checkpoint)==1 and response_messages==checkpoint,
            "unexpected physical fact order or model reply does not identify same checkpoint")
    if native is not None:
        require(ordered==native["cold_fact_kinds"] and pair(native["cold_boundary"])==(head_seq,head_rev),
                "physical head/facts differ from native cold receipt")

    seq,record_id,frame=terminal
    require(seq==head_seq and record_id==terminal_id and isinstance(frame,bytes) and 48<len(frame)<=FRAME_MAX,
            "unexpected terminal physical row")
    require(frame[:16]==b64(prev_rev)+b64(head_rev),"terminal frame revisions differ")
    data=frame[48:]
    require(frame[16:48]==row_sha(seq,record_id,prev_rev,head_rev,data),"terminal binding/physical digest differs")
    envelope=decode(data)
    require(set(envelope)=={"body","body_sha256"},"unexpected terminal envelope")
    body=envelope["body"]
    require(envelope["body_sha256"]==hashlib.sha256(canonical_json(body)).hexdigest(),"independent typed terminal body digest differs")
    require(body["version"]==1 and body["binding"]==owner and pair(body["expected"])==(prev,prev_rev),"typed terminal owner/predecessor mismatch")
    hist=body["history"]
    require(hist["kind"]=="append" and len(hist["messages"])==2,"terminal did not append the canonical two-message turn")
    user,assistant=hist["messages"]
    assistant_text=text(assistant,"Assistant")
    require(user==opening["input"] and assistant==checkpoint[0] and user["id"]!=assistant["id"] and
            text(user,"User")==a.expect_input and assistant_text and
            (a.expect_assistant is None or assistant_text==a.expect_assistant) and body["output"]["text"]==a.expect_output,
            "terminal append, checkpoint, or authoritative output content diverged")
    require(not set(p["part_id"] for p in user["parts"]).intersection(p["part_id"] for p in assistant["parts"]),
            "canonical input and output reuse part identity")
    if a.expect_redacted_key is not None:
        require(body["output"]["metadata"][a.expect_redacted_key]=="[REDACTED]","stored terminal metadata secret not redacted")
    if native is not None:
        require(frame[16:48].hex()==native["record_sha256"] and envelope["body_sha256"]==native["body_sha256"] and file_sha(a.http_receipt)==native_sha,
                "real HTTP cold receipt differs from physical digest or changed")
    existing_db(db)
    require(file_sha(db)==before,"offline verifier changed database")
    return dict(schema=fmt,source_base_history_revision=base,persisted_history_revision=head_rev,
                exactly_one_open_and_terminal=True, durable_fact_kinds=ordered,attempt_owner_verified=True,
                cryptographic_binding_and_exact_terminal_body_verified=True,canonical_append_matches_input_and_checkpoint=True,
                authoritative_output_verified=True,terminal_digest=frame[16:48].hex(),terminal_body_digest=envelope["body_sha256"],
                database_sha256=before,offline_no_db_changes=True,native_http_receipt_sha256=native_sha,
                native_http_receipt_correlated=native is not None,wire_checks_run_by_native_fixture_not_here=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--database",required=True,type=Path)
    ap.add_argument("--base-rev",type=int,default=4)
    ap.add_argument("--expect-session")
    ap.add_argument("--expect-base-seal")
    ap.add_argument("--expect-input",required=True)
    ap.add_argument("--expect-assistant")
    ap.add_argument("--expect-output",required=True)
    ap.add_argument("--expect-redacted-key")
    ap.add_argument("--streaming",action="store_true")
    ap.add_argument("--http-receipt",type=Path)
    ap.add_argument("--expect-receipt-sha")
    a=ap.parse_args()
    print(json.dumps(verify(a),indent=2))


if __name__=="__main__":
    main()
