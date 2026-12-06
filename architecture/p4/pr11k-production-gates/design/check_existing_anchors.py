#!/usr/bin/env python3
"""Confirm existing stock and opt-in-libtest anchors, without awarding a release PASS."""
import argparse
import hashlib
import json
from pathlib import Path

OLD="dc3a3a2ced3354401aa597d63b48315c401559c92abd75dac84db7ecb4d50365"
OLD_TRACE="df88cbb59879bc726b813904d549b0a697f7d344711ef36c77801de5641eb4b2"
TEST_OPT_IN="ced9be572c4b96a29a47662440f056d6cdd7d01744fc6c63e04b67ea3260a0b9"
BACKENDS={"jsonl","sqlite"}


def need(value,detail):
    if not value:
        raise ValueError(detail)


def witness(path,sha):
    need(path==path.resolve(strict=True) and path.is_file(),"expected exact canonical proof path")
    with path.open("rb") as f:
        raw=f.read(65537)
    need(0<len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==sha,"wrong receipt content SHA")
    return json.loads(raw)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--legacy-prefix-and-reopen",type=Path,required=True)
    p.add_argument("--legacy-nohook-trace",type=Path,required=True)
    p.add_argument("--selected-libtest-index",type=Path,required=True)
    a=p.parse_args()
    old=witness(a.legacy_prefix_and_reopen,OLD)
    trace=witness(a.legacy_nohook_trace,OLD_TRACE)
    idx=witness(a.selected_libtest_index,TEST_OPT_IN)
    expected={(kind,state) for kind in BACKENDS for state in ("cut","control")}
    need(len(old)==4 and {(x["backend"],x["scenario"]) for x in old}==expected,"wrong old copy matrix")
    old_flags=("same_session_uuid","original_donor_bytes_unchanged","only_private_copy_written",
               "entire_source_physical_prefix_preserved","one_new_successful_text_turn",
               "cold_second_process_same_conversation_and_display","passive_reopen_wrote_no_journal_rows")
    for x in old:
        need(x["original_role"]=="ordinary stock CLI" and all(x[k] is True for k in old_flags) and
             x["new_archive_writer_tested"] is False and
             x["resume_revision"]==x["source_revision"] and x["final_revision"]==x["source_revision"]+2 and
             x["written_rows"]==8 and x["stream_calls"]==1 and x["added_tool_or_effect_rows"]==0,
             "old stock CLI native witness changed scope")
    need(len(trace)==2 and {x["backend"] for x in trace}==BACKENDS,"wrong fresh no-hook matrix")
    for x in trace:
        need(x["source_explicitly_empty"] is True and x["no_hooks_or_tools"] is True and
             x["strict_cold_open_exact_and_read_only"] is True and x["stored_rows"]==8 and
             x["storage_requests_by_phase"]["send_stock"]["commit"]==8,"old no-hook native trace differs")
    need(idx["binary_sha256"]=="1e7e1281400badf024df3e621bc026f1e3f5de813e34b4c1794d5d492d106740"
         and set(idx["cohorts"])==BACKENDS,"not the expected selected libtest")
    for key,v in idx["cohorts"].items():
        need(v["native_one_passed"] is True and set(v["receipts"])==
             {"combined.json","external-client.json","native-cold.json","lease.json"},
             "selected libtest proof index incomplete")
        docs={name:witness(a.selected_libtest_index.parent/key/name,sha) for name,sha in v["receipts"].items()}
        combined=docs["combined.json"]
        lease=docs["lease.json"]
        client=docs["external-client.json"]
        live=docs["native-cold.json"]
        need(client["session_id"]==combined["same_session_id"]==lease["session_id"]==live["session_id"] and
             client["single_persistent_tcp_across_two_turns"] is True and client["observed_revisions"]==[2,3,4]
             and combined["terminal_count"]==2 and combined["full_http_and_fresh_sqlite_canonical_messages_match"] is True
             and lease["stable_inode_and_native_owner_verified"] is True and
             lease["same_lock_obtainable_after_last_phase"] is True and live["latest_outcome_confirmed"] is True,
             "unrelated or incomplete selected libtest proofs")
    print(json.dumps({
        "existing_stock_cli_only":{"success_cases":4,"fresh_legacy_trace_cases":2,"source_pin_preserved":True},
        "existing_selected_libtest_only":{"success_cases":2,"same_running_tcp_two_turns":True},
        "release_product_gate_not_run":["same_new_bundle_legacy_when_opt_in_absent",
                                        "selected_mismatch_before_assembly_no_legacy_fallback",
                                        "selected_regular_release_launcher_and_modules_two_sends"],
        "never_infer_release_pass_from_these_anchors":True
    },indent=2,sort_keys=True))


if __name__=="__main__":
    main()
