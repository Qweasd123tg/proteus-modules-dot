#!/usr/bin/env python3
"""Write a bounded report from two completed synthetic cohorts. Never include raw logs or credentials."""
import argparse
import json
from pathlib import Path

from cold_oracle import load
from loopback_probe import json_digest, must


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("result_root", type=Path)
    p.add_argument("report", type=Path)
    a=p.parse_args()
    files=list(a.result_root.glob("*/success.json"))
    must(len(files)==2, "expected exactly two completed cohorts")
    by={}
    for fn in files:
        record=load(fn)
        label=record["cohort"]
        must(label in ("jsonl-origin", "sqlite-origin") and label not in by, "unexpected cohort")
        must(record["stock_ordinary_http_daemon_tested"] is False and
            all(record[k] is True for k in ("genuine_selected_worker_flock_seen_and_released","cold_physical_verified",
                       "original_db_and_sidecars_unchanged","old_prefix_and_both_public_outcomes_verified",
                       "original_sources_unchanged","imported_usage_prefix_history_and_unknown_usage_verified")) and
            list(record[k] for k in ("physical_open_count","physical_terminal_count","physical_fact_count","model_exchange_count"))==[2,2,10,2],
            "missing independent durable evidence")
        w=record["selected_attach_witness"]
        must(w["revisions"]==[2,3,4] and w["bootstrap_reads"]==w["resume_reads"]==3 and
            w["idle_after_each"] is True and record["selected_attach_canonical_sha256"]==json_digest(w),
            "missing wire attach observations")
        keys=("core_sha256","worker_sha256","native_receipt_sha256","client_receipt_sha256","cold_db_sha256",
              "initial_usage_sha256","initial_history_turn_sha256","latest_history_turn_after_two_sha256",
              "selected_attach_canonical_sha256","selected_attach_witness_file_sha256","physical_open_count",
              "physical_terminal_count","physical_fact_count","model_exchange_count","revisions","message_counts")
        by[label]={k:record[k] for k in keys}
        by[label].update(bootstrap_reads=w["bootstrap_reads"],resume_reads=w["resume_reads"])
    must(len({r["core_sha256"] for r in by.values()})==len({r["worker_sha256"] for r in by.values()})==1,
         "cohorts did not execute the same Core and worker")
    report=dict(format="pr11q-external-selected-attach/v1",cohorts=by,
                ordinary_stock_listener=False,desktop_gui_tested=False,public_usage_routes=False,streamed_resume=False)
    with a.report.open("x") as o:
        json.dump(report,o,indent=2,sort_keys=True);o.write("\n")

if __name__=="__main__":
    main()
