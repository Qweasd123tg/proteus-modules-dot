#!/usr/bin/env python3
"""Re-hash two physical journal terminals from the same-run listener;
compare public revisions and preserve exact stock seed. Read-only after exit."""
import argparse
import json
from pathlib import Path

from loopback_probe import json_digest,must
from restart_probe import pinned
from two_turn_probe import INPUTS,OUTPUTS
from verify_committed_http_db import FORMAT,decode,file_sha,uid
from verify_restart_chain import snapshot,verify_turn

MODEL={"provider":"fake","model":"fake-tool-model"}
PROFILE="d6300fe5f212dc38bec2c6f77b23333b823439c88117114fb2cd10cd57555b5a"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--database",type=Path,required=True)
    for k in ("client","native","stock-seed","stock-birth"):
        p.add_argument("--"+k,type=Path,required=True)
        p.add_argument("--"+k+"-sha",required=True)
    p.add_argument("--effective-profile-sha256",default=PROFILE)
    a=p.parse_args()
    client=pinned(a.client,a.client_sha)
    native=pinned(a.native,a.native_sha)
    seed=pinned(a.stock_seed,a.stock_seed_sha)
    birth=pinned(a.stock_birth,a.stock_birth_sha)
    must(client["test_only_two_turn_tcp_same_session"] is True and client["single_persistent_tcp_across_two_turns"] is True
         and client["both_exact_distinct_typed_outputs"] is True and
         client["fixed_profile_override_and_foreign_alias_refused"] is True and
         client["first_request_id_repeat_refused_before_followup"] is True and
         client["third_send_refused"] is True and client["observed_revisions"]==[2,3,4] and
         client["observed_message_counts"]==[2,4,6],"external sequential ordinary TCP proof not complete")
    session=birth["session_id"]
    must(client["session_id"]==native["session_id"]==session and
         native["phase"]=="two-turn" and native["latest_outcome_confirmed"] is True and
         birth["boundary"]==native["birth_boundary"]=={"session_seq":0,"history_revision":2} and
         native["canonical_seed_sha256"]==birth["canonical_seed_sha256"]==json_digest(seed) and
         native["physical_finish_calls"]==2 and native["same_operation_readback_calls"]==1 and
         native["effective_profile_sha256"]==a.effective_profile_sha256,
         "fixture provenance, authority, counters or exact profile digest differs")
    scope,log,generation,seal=[birth[k] for k in ("scope","log_id","generation","base_seal_sha256")]
    must(all(native[k]==birth[k] for k in ("scope","log_id","generation","base_seal_sha256")) and
         (a.database.parent.parent.name,a.database.parent.name)==(scope,log),
         "cold witness not this selected physical activation")
    dbsha,head,openings,terminals,facts=snapshot(a.database)
    must(head==(1,FORMAT.decode(),scope,log,session,generation,2,seal,2,4) and
         len(openings)==len(terminals)==2 and len(facts)==10,"same DB does not have exactly two authorized durable turns")
    hist=seed["conversation"]["messages"]
    must(len(hist)==2,"wrong fixture seed length")
    hashes=[json_digest(hist)]
    observed=[];owners=set();tid=set();epochs=[];profiles=[];exchange_ids=set()
    for i in range(2):
        selected_facts=facts[5*i:5*i+5]
        t=verify_turn(head,openings[i],terminals[i],selected_facts,i+1,INPUTS[i],OUTPUTS[i],owners)
        pair=t.pop("appended_messages")
        opened=decode(openings[i][5][32:])
        attrs=opened["opened"]["payload"]
        turn_id=opened["binding"]["attribution"]["agent"]["turn_id"]
        must(turn_id not in tid and attrs["intent"] is None,"reused owner/turn or unexpected per-turn intent")
        tid.add(turn_id)
        epochs.append(attrs["module_epoch"])
        profile=dict(attrs["config_snapshot"])
        at=profile.pop("ts")
        must(type(at) is int and profile["permission_mode_default"]=="normal" and
             profile["active_provider"]=="fake" and profile["profile_name"]=="dev-basic" and
             profile["model"]==MODEL and profile["tools"]==[] and profile["modules"]["hooks"]==[] and
             profile["agent_control_surface"]=="none","unexpected effective profile/mode or tool setup")
        profiles.append(profile)
        req=decode(selected_facts[2][3][32:])["entry"]["payload"]
        res=decode(selected_facts[3][3][32:])["entry"]["payload"]
        xid=req["exchange_id"]
        uid(xid)
        must(xid not in exchange_ids and res["exchange_id"]==xid and
             req["origin"]=="direct" and req["owner"]=={"owner":"workflow"} and
             req["request"]["messages"]==hist+[pair[0]] and
             req["request"]["model"]==MODEL and req["request"]["tools"]==[],
             "model request/response pair not uniquely bound to complete correct preceding history")
        exchange_ids.add(xid)
        hist=hist+pair
        hashes.append(json_digest(hist))
        observed.append(t)
    must(profiles[0]==profiles[1] and epochs[0]==epochs[1],"durable profile or module generation changed between turns")
    mids=[m["id"] for m in hist]
    parts=[p["part_id"] for m in hist for p in m["parts"]]
    must(len(set(mids))==len(mids)==6 and len(set(parts))==len(parts),"canonical message or part identity reused")
    must(hashes==client["canonical_history_sha256_by_revision"],"ordinary HTTP history does not match native physical appends")
    must(len(native["turns"])==2 and all(observed[0][key]!=observed[1][key] for key in
          ("opened_id","execution_id","terminal_operation_id","record_sha256","body_sha256")),
         "native report involves missing or duplicate typed outcome")
    for i,(t,native_t) in enumerate(zip(observed,native["turns"])):
        must(native_t["predecessor"]=={"session_seq":i,"history_revision":i+2} and
             native_t["cold_boundary"]=={"session_seq":i+1,"history_revision":i+3} and
             native_t["cold_history_messages_sha256"]==hashes[i+1] and
             native_t["typed_output"]["text"]==OUTPUTS[i] and
             native_t["typed_output"]["metadata"]["secret"]=="[REDACTED]" and
             native_t["input_text"]==INPUTS[i] and all(t[k]==native_t[k] for k in
             ("opened_id","execution_id","terminal_operation_id","record_sha256","body_sha256")),
             "fresh native reader does not match exact physical or external turn")
    must(file_sha(a.database)==dbsha,"physical offline verifier changed database")
    print(json.dumps(dict(same_session_id=session,same_tcp_observed_three_revisions=True,
        old_new_revisions=[2,3,4],preserved_exact_seed_and_prior_turn_prefix=True,
        full_http_and_fresh_sqlite_canonical_messages_match=True,terminal_count=2,admission_count=2,
        owned_fact_count=10,one_recorded_model_pair_per_turn_bound_to_exact_prior_history=True,
        durable_normal_profile_equal_excluding_capture_timestamp=True,
        same_module_epoch=True,durable_profile_snapshot_sha256=json_digest(profiles[0]),
        pinned_effective_profile_sha256=a.effective_profile_sha256,
        database_sha256=dbsha,old_seed_receipt_sha256=a.stock_seed_sha,
        native_cold_receipt_sha256=a.native_sha,external_client_receipt_sha256=a.client_sha,
        physical_read_only_no_db_changes=True,turns=observed),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
