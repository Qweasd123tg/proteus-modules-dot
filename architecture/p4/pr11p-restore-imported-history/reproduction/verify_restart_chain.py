#!/usr/bin/env python3
"""Read-only check of two committed attempts on an exited synthetic restart clone.

Neither the source nor the clone is written, opened for recovery, or postprocessed.
No runtime imports; independently rehash the on-disk bytes and correlate external
HTTP /conversation view and the original pin. Reject uncheckpointed SQLite files.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from loopback_probe import json_digest, must
from restart_probe import FIRST_INPUT, FIRST_OUTPUT, SECOND_INPUT, SECOND_OUTPUT, expected, pinned
from verify_committed_http_db import (
    FIVE, FORMAT, FRAME_MAX, b64, canonical_json, decode, existing_db, file_sha, pair, text, uid
)
HEX = re.compile(r"[0-9a-f]{64}\Z")


def snapshot(path):
    existing_db(path)
    actual=file_sha(path)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True,timeout=1)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        must(conn.execute("PRAGMA quick_check").fetchall()==[("ok",)],"failed immutable SQLite integrity")
        must(conn.execute("PRAGMA foreign_key_check").fetchall()==[],"unexpected attempt foreign key")
        tbl={name for name, in conn.execute("SELECT name FROM main.sqlite_master WHERE type='table'")}
        must(tbl=={"journal","conversation_head","conversation_open","conversation_fact"},"unexpected physical schema")
        [head]=conn.execute("SELECT singleton,format,scope,log_id,session_id,generation,base_history_revision,base_seal_sha256,sequence,history_revision FROM conversation_head").fetchall()
        opens=conn.execute("SELECT previous_seq,opened_id,execution_id,terminal_id,previous_rev,payload,fact_count,fact_bytes FROM conversation_open ORDER BY previous_seq").fetchall()
        terminal=conn.execute("SELECT sequence,record_id,payload FROM journal ORDER BY sequence").fetchall()
        facts=conn.execute("SELECT fact_id,open_seq,ordinal,payload FROM conversation_fact ORDER BY open_seq,ordinal").fetchall()
    existing_db(path)
    must(file_sha(path)==actual,"immutable read changed fixture SQLite file")
    return actual,head,opens,terminal,facts


def verify_turn(head,op,term,facts,step,user_text,out_text,seen):
    _,_,scope,log_id,session,generation,base,seal,_,_=head
    prev,opened_id,exec_id,terminal_id,prev_rev,frame,count,total_bytes=op
    must(prev==step-1 and prev_rev==base+step-1 and count==len(facts)==5
         and total_bytes==sum(len(r[-1]) for r in facts),"unexpected open or fact budget")
    ids=(opened_id,exec_id,terminal_id)
    must(len(set(ids))==3 and not set(ids).intersection(seen),"duplicate opening/terminal ownership")
    seen.update(ids)
    fixed=FORMAT+b"".join(uid(x) for x in (scope,log_id,session,generation))
    owner_wire=b"".join(uid(x) for x in ids)

    def row_hash(seq,key,old,new,body):
        return hashlib.sha256(fixed+uid(key)+b64(base)+seal.encode()+b64(seq)+b64(old)+b64(new)+body).digest()

    def owned(blob,ordinal,key):
        must(isinstance(blob,bytes) and 32<len(blob)<=FRAME_MAX,"unexpected owned frame size")
        body=blob[32:]
        h=hashlib.sha256(b"ConversationOwned/v1"+owner_wire+row_hash(prev,key,prev_rev,ordinal,body)).digest()
        must(h==blob[:32],"owned physical record hash mismatch")
        return decode(body)

    opening=owned(frame,0,opened_id)
    must(set(opening)=={"binding","input","opened","version"} and opening["version"]==1 and
         opening["opened"]["kind"]=="turn_opened","unknown opening body")
    a=opening["binding"]["attribution"]
    must(opening["binding"]["opened_record_id"]==opened_id and opening["binding"]["operation_id"]==terminal_id and
         a["execution_id"]==exec_id and a["agent"]["session_id"]==session,"typed owner does not match physical row")
    uid(a["agent"]["turn_id"]);uid(a["agent"]["thread_id"])
    attrs=opening["opened"]["payload"]
    must(attrs["base_history_revision"]==prev_rev and attrs["task"]["text"]==user_text and
         text(opening["input"],"User")==user_text,"wrong admitted text/boundary")
    model=None
    checkpoint=None
    names=[]
    for idx,(key,parent,ordinal,blob) in enumerate(facts,1):
        must(parent==prev and ordinal==idx and key not in seen,"unexpected fact attribution/order/identity")
        seen.add(key)
        fact=owned(blob,idx,key)
        if fact["kind"]=="journal":
            kind=fact["entry"]["kind"]
            names.append(kind)
            if kind=="model_response_recorded":
                outcome=fact["entry"]["payload"]["outcome"]
                must(model is None and outcome["status"]=="response" and outcome["response"]["tool_calls"]==[],"not a single plain model response")
                model=outcome["response"]["messages"]
        else:
            must(set(fact)=={"kind","messages"} and fact["kind"]=="checkpoint" and checkpoint is None,
                 "unexpected durable phase")
            names.append(fact["kind"])
            checkpoint=fact["messages"]
    must(names==FIVE and model==checkpoint and len(model)==1,"wrong ordered facts or model checkpoint")

    seq,key,term_frame=term
    must(seq==step and key==terminal_id and isinstance(term_frame,bytes) and
         48<len(term_frame)<=FRAME_MAX and term_frame[:16]==b64(prev_rev)+b64(prev_rev+1),"wrong terminal ordinal/header")
    raw=term_frame[48:]
    rh=term_frame[16:48]
    must(rh==row_hash(seq,key,prev_rev,prev_rev+1,raw),"terminal physical seal mismatch")
    env=decode(raw)
    must(set(env)=={"body","body_sha256"},"unknown typed terminal frame")
    b=env["body"]
    bh=env["body_sha256"]
    must(bh==hashlib.sha256(canonical_json(b)).hexdigest() and b["version"]==1 and
         b["binding"]==opening["binding"] and pair(b["expected"])==(prev,prev_rev),"typed terminal hash or owner mismatch")
    must(b["output"]["text"]==out_text and b["output"]["metadata"]["secret"]=="[REDACTED]",
         "authoritative stored outcome or redaction differs")
    history=b["history"]
    must(history["kind"]=="append" and history["messages"]==[opening["input"],model[0]],
         "terminal append differs from open and checkpoint")
    user,assistant=history["messages"]
    model_text=f'Fake final answer. task="{user_text}"; context_chunks=0; tools=0'
    must(text(user,"User")==user_text and text(assistant,"Assistant")==model_text and model_text!=out_text,
         "canonical pair incorrectly equals typed output or another model turn")
    return dict(old_revision=prev_rev,new_revision=prev_rev+1,ordinal=step,opened_id=opened_id,execution_id=exec_id,
                terminal_operation_id=terminal_id,record_sha256=rh.hex(),body_sha256=bh,
                ordered_fact_kinds=names,appended_messages=history["messages"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("source-db","database","prior-native","prior-client","restart-client","stock-seed"):
        p.add_argument("--"+k,type=Path,required=True)
    for k in ("source-db-sha","prior-native-sha","prior-client-sha","restart-client-sha","stock-seed-sha"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--restart-native",type=Path)
    p.add_argument("--restart-native-sha")
    p.add_argument("--second-output",default=SECOND_OUTPUT)
    a=p.parse_args()
    must(not a.source_db.samefile(a.database),
         "demo requires an independent file copy, not writing original SQLite")
    native,old_client=expected(a)
    client=pinned(a.restart_client,a.restart_client_sha)
    seed=pinned(a.stock_seed,a.stock_seed_sha)
    must(json_digest(seed)==native["canonical_seed_sha256"] and
         client["prior_native_receipt_sha256"]==a.prior_native_sha and client["prior_client_receipt_sha256"]==a.prior_client_sha and
         client["same_session_id"]==native["session_id"] and client["before_revision"]==3 and client["after_revision"]==4 and
         client["before_messages"]==4 and client["after_messages"]==6 and
         client["one_distinct_followup_accepted"] is True and client["third_send_refused"] is True,
         "unrelated first/second HTTP evidence or seed")
    ohash,oh,oo,ot,of=snapshot(a.source_db)
    dhash,dh,do,dt,df=snapshot(a.database)
    must(ohash==a.source_db_sha,"original fixture changed since its independent verification")
    must(oh[:8]==dh[:8] and oh[:2]==(1,FORMAT.decode()) and oh[6]==2 and HEX.fullmatch(oh[7]) and
         oh[8:]==(1,3) and dh[8:]==(2,4),"foreign activation or nonconsecutive head")
    scope,log,session,generation,seal=(native[k] for k in ("scope","log_id","session_id","generation","base_seal_sha256"))
    must((oh[2],oh[3],oh[4],oh[5],oh[7])==(scope,log,session,generation,seal) and
         all((db.parent.parent.name,db.parent.name)==(scope,log) for db in (a.source_db,a.database)),
         "new SQLite DB not bound to same scope/generation/slot")
    must((len(oo),len(ot),len(of),len(do),len(dt),len(df))==(1,1,5,2,2,10) and
         do[:1]==oo and dt[:1]==ot and df[:5]==of,"old open/fact/terminal core bytes changed or extra attempt")
    seen=set()
    first=verify_turn(dh,do[0],dt[0],df[:5],1,FIRST_INPUT,FIRST_OUTPUT,seen)
    second=verify_turn(dh,do[1],dt[1],df[5:],2,SECOND_INPUT,a.second_output,seen)
    must(all(first[k]==native[k] for k in ("opened_id","execution_id","terminal_operation_id","record_sha256","body_sha256")) and
         first["record_sha256"]!=second["record_sha256"] and FIRST_OUTPUT!=a.second_output,
         "first attestation changed or the second outcome reused its terminal")
    prefix=seed["conversation"]["messages"]+first.pop("appended_messages")
    final=prefix+second.pop("appended_messages")
    mids=[m["id"] for m in final]
    parts=[p["part_id"] for m in final for p in m["parts"]]
    must(len(set(mids))==len(mids)==6 and len(set(parts))==len(parts),"canonical message/part IDs were reused")
    must(json_digest(prefix)==client["before_canonical_sha256"]==native["cold_history_messages_sha256"] and
         json_digest(final)==client["after_canonical_sha256"],
         "old seed + two physically decoded canonical appends do not exactly reproduce socket history")
    native_projection={}
    if a.restart_native:
        restart=pinned(a.restart_native,a.restart_native_sha)
        must(all(native[k]==restart[k] for k in ("session_id","scope","log_id","generation","base_seal_sha256")) and
             restart["original_seed_sha256"]==native["canonical_seed_sha256"] and
             restart["previous_db_sha256"]==ohash and restart["old_messages"]==4 and restart["appended_messages"]==2 and
             restart["cold_fact_kinds"]==second["ordered_fact_kinds"] and
             restart["previous_boundary"]=={"session_seq":1,"history_revision":3} and
             restart["cold_boundary"]=={"session_seq":2,"history_revision":4} and
             restart["previous_history_messages_sha256"]==json_digest(prefix) and
             restart["cold_history_messages_sha256"]==json_digest(final) and
             restart["typed_output"]["text"]==a.second_output and
             restart["typed_output"]["metadata"]["secret"]=="[REDACTED]" and
             all(first[k]==restart["previous_"+k] and second[k]==restart[k] for k in
                 ("opened_id","execution_id","terminal_operation_id","record_sha256","body_sha256")),
             "exact native cold first/second result or history differs from raw SQLite and external TCP")
        native_projection={"cold_native_receipt_correlated":True,"restart_native_receipt_sha256":a.restart_native_sha}
    must(file_sha(a.source_db)==ohash and file_sha(a.database)==dhash,"verifier changed either database")
    print(json.dumps(dict(same_session_id=session,old_sqlite_head=[1,3],new_sqlite_head=[2,4],
                          old_open_fact_terminal_rows_byte_identical=True,full_tcp_canonical_history_matches_exact_physical_appends=True,
                          exact_distinct_typed_results_and_owner_chain=True,original_database_sha256=ohash,
                          restarted_database_sha256=dhash,read_only_no_db_changes=True,one_persisted_model_pair_per_turn=True,
                          first=first,second=second,**native_projection),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
