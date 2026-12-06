"""Read-only verification of paired /send socket after both processes expire."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent/"wal"))
from run_pair import committed_image,raw_closed_fingerprints
from lease_witness import canonical,stable
from sqlite_passive_snapshot import sha
from loopback_probe import canonical_uuid,json_digest,must
from two_turn_probe import INPUTS,OUTPUTS
from verify_restart_chain import snapshot,verify_turn
from verify_committed_http_db import FORMAT,decode,file_sha


def load(p, max_size=65536):
    canonical(p,cap=max_size)
    return json.loads(p.read_bytes())


def check(case,db,seed,birth,native,client,legacy_usage,lock_fd=None):
    session=canonical_uuid(birth["session_id"])
    scope,log,generation,seal=[birth[k] for k in ("scope","log_id","generation","base_seal_sha256")]
    must(client["proof_format"]=="pr11r-selected-async/v1" and client["public_usage_routes_unchanged_unavailable"] is True and
         client["same_keepalive_tcp_for_canonical_revision_checks"] is True and
         client["distinct_accepted_run_ids"] is True and client["matching_active_and_terminal_frames"] is True and
         client["wrong_alias_did_not_change_views"] is True and client["ordinary_valid_send_count"]==2 and
         client["revisions"]==[2,3,4] and client["message_counts"]==[2,4,6],
         "external loopback proof incomplete")
    must(client["session_id"]==native["session_id"]==session and
         all(native[k]==birth[k] for k in ("scope","log_id","base_seal_sha256")) and
         native["send_async_count"]==native["ordinary_send_count"]==2 and native["legacy_storage"] is False and
         native["selected_bind_and_accept"] is True and native["initial_revision"]==birth["boundary"] and native["final_history_revision"]==4 and
         birth["boundary"]=={"session_seq":0,"history_revision":2} and
         birth["canonical_seed_sha256"]==json_digest(seed) and
         (db.parent.parent.name,db.parent.name)==(scope,log),
         "wrong fixture provenance or native listener scope")
    lock=db.parent.parent/f".{log}.write.lock"
    private=lock_fd is None
    if private:
        lock_fd=os.open(lock,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        lock_info=canonical(lock,cap=64)
        must(stable(lock_info)==stable(os.fstat(lock_fd)),"closed stable inode differs")
        fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:
            raw=raw_closed_fingerprints(db)
            cold=committed_image(case,db,raw)
            db_sha,head,opens,terms,facts=snapshot(cold)
            must(raw_closed_fingerprints(db)==raw,"independent check changed raw original/WAL")
        finally:
            fcntl.flock(lock_fd,fcntl.LOCK_UN)
    finally:
        if private: os.close(lock_fd)
    must(head==(1,FORMAT.decode(),scope,log,session,generation,2,seal,2,4) and
         len(opens)==len(terms)==2 and len(facts)==10,
         "wrong alias or denied auth wrote extra turn/fact/journal entries")
    history=list(seed["conversation"]["messages"])
    prefix_hashes=[json_digest(history)]
    must(len(history)==2 and client["seed_messages_sha256"]==prefix_hashes[0],"old canonical seed mismatch")
    owner_ids=set();exchange_ids=set();turns=[];epochs=[];profile=[]
    for i in range(2):
        f=facts[i*5:(i+1)*5]
        t=verify_turn(head,opens[i],terms[i],f,i+1,INPUTS[i],OUTPUTS[i],owner_ids)
        pair=t.pop("appended_messages")
        request=decode(f[2][3][32:])["entry"]["payload"]
        result=decode(f[3][3][32:])["entry"]["payload"]
        expected=request["request"]
        uid=canonical_uuid(request["exchange_id"])
        must(uid not in exchange_ids and uid==result["exchange_id"] and
             request["origin"]=="direct" and request["owner"]=={"owner":"workflow"} and
             expected["messages"]==history+[pair[0]] and expected["tools"]==[] and
             expected["model"]=={"provider":"fake","model":"fake-tool-model"},
             "model exchange repeated or mismatched to the exact historical prefix")
        exchange_ids.add(uid)
        opened=decode(opens[i][5][32:])["opened"]["payload"]
        conf=dict(opened["config_snapshot"]);ts=conf.pop("ts")
        must(type(ts) is int and conf["tools"]==[] and conf["modules"]["hooks"]==[] and
             conf["permission_mode_default"]=="normal","unexpected fixture authorities")
        profile.append(conf)
        epochs.append(opened["module_epoch"])
        history+=pair
        prefix_hashes.append(json_digest(history))
        turns.append(t)
    must(profile[0]==profile[1] and epochs[0]==epochs[1] and
         prefix_hashes==client["canonical_history_sha256_by_revision"]==native["canonical_history_sha256_by_revision"] and
         prefix_hashes[-1]==native["redacted_history_sha256"] and
         len({m["id"] for m in history})==6 and len({p["part_id"] for m in history for p in m["parts"]})==6,
         "native visible history, independent client or old canonical prefix disagrees")
    last_frame=decode(terms[-1][-1][48:])["body"]
    last_turn=canonical_uuid(last_frame["binding"]["attribution"]["agent"]["turn_id"])
    old_turn_hash=legacy_usage["old_turn_id_sha256"]
    old_usage_hash=legacy_usage["old_usage_sha256"]
    final_turn_hash=json_digest(last_turn)
    must(final_turn_hash!=old_turn_hash and
         native["usage_scope"]=="verified_imported_prefix_only" and
         native["initial_usage_sha256"]==native["usage_after_two_sha256"]==old_usage_hash and
         native["initial_history_turn_sha256"]==old_turn_hash and
         native["latest_history_turn_after_two_sha256"]==final_turn_hash,
         "runtime resume did not preserve literal usage/initial turn or latest turn differs from cold terminal")
    must(file_sha(cold)==db_sha and raw_closed_fingerprints(db)==raw,"original DB changed during evidence read")
    return dict(cold_physical_verified=True,independent_cold_copy=cold!=db,cold_included_nonempty_wal=bool(raw.get("-wal",{}).get("bytes")),
        original_db_and_sidecars_unchanged=True,wal_bytes=raw.get("-wal",{}).get("bytes",0),
        cold_db_sha256=db_sha,ordinary_loopback_tcp=True,old_prefix_and_both_durable_typed_outcomes_verified=True,
        physical_terminal_count=2,physical_open_count=2,physical_fact_count=10,model_exchange_count=2,
        fixed_profile_and_module_epoch=True,denied_requests_left_no_extra_physical_rows=True,
        revisions=[2,3,4],message_counts=[2,4,6],session_id=session,
        imported_usage_prefix_history_and_unknown_usage_verified=True,
        initial_usage_sha256=old_usage_hash,initial_history_turn_sha256=old_turn_hash,
        usage_after_two_sha256=old_usage_hash,latest_history_turn_after_two_sha256=final_turn_hash,
        imported_usage_prefix_revision=legacy_usage["usage_prefix_revision"],
        usage_routes_remain_unavailable=True,live_suffix_usage_aggregation_tested=False)
