#!/usr/bin/env python3
"""Compare full phase sequence and canonical wire, not only accepted results."""
import argparse, hashlib, json, re
from pathlib import Path
from check_namespaces import BASE_SHA, BASE_TREE, CANDIDATE_TREE, FORMATS, STORE_SHA, STORE_TREE, need

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path);p.add_argument("after",type=Path);p.add_argument("compact",type=Path)
    p.add_argument("--candidate-sha",required=True)
    a=p.parse_args()
    need(re.fullmatch("[0-9a-f]{64}",a.candidate_sha) and a.candidate_sha!=BASE_SHA,"unsealed candidate sha")
    controls=[json.loads(f.read_bytes()) for f in (a.before,a.after)]
    pins=[(BASE_TREE,BASE_SHA),(CANDIDATE_TREE,a.candidate_sha)]
    for result,(tree,digest) in zip(controls,pins):
        need(result["source_tree"]==dict(core=tree,worker=STORE_TREE),"wrong source pins")
        need(result["binary_sha256"]==dict(core=digest,worker=STORE_SHA),"wrong binary pins")
        need(set(result["cases"])==set(FORMATS),"incomplete matrix")
    before,after=controls
    need(before["normalization"]==after["normalization"],"diagnostic normalization changed")
    for fmt in FORMATS:
        b,e=before["cases"][fmt],after["cases"][fmt]
        need(b["phases"].keys()==e["phases"].keys(),fmt+": phase sets differ")
        for phase in b["phases"]:
            need(b["phases"][phase]==e["phases"][phase],fmt+" "+phase+": "+repr((b["phases"][phase],e["phases"][phase])))
        need(b==e,fmt+": physical/accounting outcome differs")
    v=dict(source_trees=[b["source_tree"] for b in controls],binary_hashes=[b["binary_sha256"] for b in controls],
           normalized_report_sha256=[hashlib.sha256(f.read_bytes()).hexdigest() for f in (a.before,a.after)],
           ordered_methods_wire_stdout_and_normalized_stderr_identical=True,
           normalization=before["normalization"],
           cases={fmt:dict(cold_hosts=b["cold_hosts"],sdk_processes=b["sdk_processes"],
                phases=sorted(b["phases"]),expected_rows_per_completed_event=b["expected_rows_per_completed_event"],
                original_durable_bytes_and_history_unchanged=b["original_durable_bytes_and_history_unchanged"])
                for fmt,b in before["cases"].items()})
    with a.compact.open("x") as f:json.dump(v,f,sort_keys=True,indent=2);f.write("\n")
    print("All four independent native formats match through the 05m namespace ownership refactor")
if __name__=="__main__":main()
