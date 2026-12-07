#!/usr/bin/env python3
"""Reconcile external SSE, fresh native cold receipt, exact independent stock seed
and actual SQLite terminal bytes after the synthetic listener has exited."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from loopback_probe import FIXTURE_INPUT,FIXTURE_OUTPUT,json_digest,must
from verify_committed_http_db import decode,existing_db,file_sha,verify


def pinned(path,requested):
    must(path==path.resolve(strict=True) and path.is_file(),"expected canonical private proof file")
    with path.open("rb") as f:
        raw=f.read(2<<20)
    must(0<len(raw)<(2<<20) and hashlib.sha256(raw).hexdigest()==requested,"foreign proof or receipt hash")
    return decode(raw)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("database","native","client","stock-seed","stock-birth"):
        p.add_argument("--"+k,required=True,type=Path)
        if k!="database":
            p.add_argument("--"+k+"-sha",required=True)
    a=p.parse_args()
    native=pinned(a.native,a.native_sha)
    client=pinned(a.client,a.client_sha)
    seed=pinned(a.stock_seed,a.stock_seed_sha)
    birth=pinned(a.stock_birth,a.stock_birth_sha)
    phase=client["phase"]
    recovered=phase=="sse-recovered"
    must(phase in ("sse-recovered","sse-unknown") and native["phase"]==phase and
         client["same_session_id"]==native["session_id"]==birth["session_id"] and
         native["canonical_seed_sha256"]==birth["canonical_seed_sha256"]==json_digest(seed) and
         native["birth_boundary"]==birth["boundary"]=={"session_seq":0,"history_revision":2},
         "proofs do not bind same old exact fixture/phase/session")
    for k in ("scope","log_id","generation","base_seal_sha256"):
        must(birth[k]==native[k],"cold receipt belongs to other activation")
    must(all(client[n] is True for n in (
        "test_only_true_tcp_sse","disconnected_first_stream_while_ack_held","held_fresh_stream_409",
        "held_warm_read_409","no_existing_stream_progress_before_release","physical_commit_marker_before_release",
        "auth_401_origin_403_foreign_alias_400")), "independent held transport proof missing")
    must(native["physical_finish_calls"]==native["same_operation_readback_calls"]==1 and
         native["cold_boundary"]=={"session_seq":1,"history_revision":3} and
         native["live_history_matches_cold"] is recovered,
         "native test did not independently correlate one actual physical commit with matching caller authority")
    report=verify(SimpleNamespace(database=a.database,http_receipt=None,expect_receipt_sha=None,
        base_rev=2,expect_session=birth["session_id"],expect_base_seal=birth["base_seal_sha256"],
        expect_input=FIXTURE_INPUT,expect_output=FIXTURE_OUTPUT,
        expect_assistant='Fake final answer. task="ordinary migrated hello"; context_chunks=0; tools=0',
        expect_redacted_key="secret",streaming=False))
    db_sha=report["database_sha256"]
    must(report["terminal_digest"]==native["record_sha256"] and
         report["terminal_body_digest"]==native["body_sha256"] and
         report["durable_fact_kinds"]==native["cold_fact_kinds"],
         "native receipt does not identify same physical terminal")
    existing_db(a.database)
    with closing(sqlite3.connect(a.database.as_uri()+"?mode=ro&immutable=1",uri=True,timeout=1)) as r:
        [head]=r.execute("SELECT scope,log_id,session_id,generation,base_seal_sha256 FROM conversation_head").fetchall()
        must(head==tuple(birth[k] for k in ("scope","log_id","session_id","generation","base_seal_sha256")),
             "SQLite file bound to different generation/scope")
        [owner]=r.execute("SELECT opened_id,execution_id,terminal_id FROM conversation_open").fetchall()
        must(owner==tuple(native[k] for k in ("opened_id","execution_id","terminal_operation_id")),
             "native reopened different physical attempt")
        [(frame,)]=r.execute("SELECT payload FROM journal WHERE sequence=1").fetchall()
    existing_db(a.database)
    must(file_sha(a.database)==db_sha,"checker or other process changed database")
    seed_messages=seed["conversation"]["messages"]
    body=decode(frame[48:])["body"]
    full=seed_messages+body["history"]["messages"]
    must(len(seed_messages)==2 and json_digest(seed_messages)==client["seed_canonical_sha256"]
         and len(full)==4 and json_digest(full)==native["cold_history_messages_sha256"],
         "physical append plus pinned stock messages does not reproduce actual cold canonical history")
    if recovered:
        must(client["authoritative_success_frames"]==client["confirmed_snapshot_frames"]==1 and
             client["final_reconnect_snapshot_only"] is True and
             (client["exact_output_matches_sync"] is True if client["stream_output_projection"]=="raw" else
              client["stream_output_projection"]=="redacted" and client["exact_redacted_stream_projection"] is True) and
             client["confirmed_live_history_revision"]==3 and client["confirmed_canonical_sha256"]==json_digest(full),
             "recovered TCP SSE and warm whole history differ from cold and physical rows")
    else:
        must(client["authoritative_success_frames"]==client["confirmed_snapshot_frames"]==0 and
             client["stream_error_and_clean_close"] is True and
             client["fresh_stream_and_warm_reads_stay_409"] is True and "confirmed_canonical_sha256" not in client and
             (client.get("generic_stream_error_only") is True if client["stream_output_projection"]=="redacted" else
              client["stream_output_projection"]=="raw"),
             "unknown wire incorrectly reports or allows a warm result")
    print(json.dumps(dict(phase=phase,stream_output_projection=client["stream_output_projection"],
        stream_output_fields_redacted=client.get("exact_redacted_stream_projection",False),
        generic_stream_error_only=client.get("generic_stream_error_only",False),one_terminal_record_after_exited_process=True,
        old_revision=2,cold_revision=3,one_physical_model_request_and_response=True,
        external_authoritative_success_events=client["authoritative_success_frames"],
        cold_transcript_equals_exact_physical_append=True,
        warm_transcript_equals_full_cold_only_when_recovered=recovered,
        original_stock_seed_unchanged=True,db_unchanged_by_offline_checker=True,
        phase_where_commit_remains_unknown_to_client=not recovered,
        external_client_receipt_sha256=a.client_sha,cold_native_receipt_sha256=a.native_sha,
        database_sha256=db_sha,physical_terminal_sha256=report["terminal_digest"],
        physical_terminal_body_sha256=report["terminal_body_digest"]),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
