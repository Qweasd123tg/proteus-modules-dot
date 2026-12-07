#!/usr/bin/env python3
"""Bounded public summary; no contacts, tokens, session IDs or absolute paths."""
import argparse,json
from pathlib import Path
from cold_oracle import load
from loopback_probe import must,json_digest
p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
by={}
for f in a.root.glob("*/success.json"):
    s=load(f);label=s["cohort"]
    must(label in ("jsonl-origin","sqlite-origin") and label not in by,"wrong cohort")
    must(all(s[k] for k in ("genuine_selected_worker_flock_seen_and_released","original_sources_unchanged",
      "cold_physical_verified","original_db_and_sidecars_unchanged","old_prefix_and_both_durable_typed_outcomes_verified",
      "paged_native_and_client_views_matched")),
      "missing physical witness")
    must([s[k] for k in ("physical_open_count","physical_terminal_count","physical_fact_count","model_exchange_count")]
         ==[2,2,10,2] and s["revisions"]==[2,3,4] and s["message_counts"]==[2,4,6] and
         json_digest(s["selected_async_witness"])==s["selected_async_canonical_sha256"],"wrong terminal record")
    keys=("core_sha256","worker_sha256","native_receipt_sha256","client_receipt_sha256","selected_async_canonical_sha256",
          "selected_async_file_sha256","physical_open_count","physical_terminal_count","physical_fact_count",
           "model_exchange_count","revisions","message_counts","cold_db_sha256","wire","wal_bytes","cold_included_nonempty_wal",
          "paging","selected_paged_file_sha256","selected_paged_canonical_sha256")
    keys=keys+("selected_cursor",)
    cur=s["selected_cursor"]
    must(cur==dict(attach_revisions=[2,3,4], direct_cursor_positions=[[0],[0],[0],[0]],
                   snapshot_before=[0,0,0], snapshot_tail_counts=[2,4,6], delayed_revision_alignment=True,
                   reconnect_cursor_unchanged=True), "missing real short-wire cursor receipt")
    pg=s["paging"]
    must(pg["named_offsets_verified"]==15 and pg["stale_tokens_rejected"]==3 and pg["largest_actual_history"]==6 and
         pg["cross_50_live_paging_not_tested"] and pg["reconstructed_ordered_unique_rows"], "bad boundary proof")
    by[label]={k:s[k] for k in keys}
must(set(by)=={"jsonl-origin","sqlite-origin"} and all(len({c[k] for c in by.values()})==1 for k in ("core_sha256","worker_sha256")),"incomplete pair")
with a.out.open("x") as out:
    json.dump(dict(format="pr11t-selected-cursor-wire-v1",cohorts=by,test_only=True,desktop_gui_tested=False,stock_daemon_tested=False),
              out,indent=2,sort_keys=True);out.write("\n")
