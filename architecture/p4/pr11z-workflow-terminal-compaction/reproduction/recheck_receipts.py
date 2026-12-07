#!/usr/bin/env python3
"""Read-only independent confirmation of the two sealed synthetic cases.
Never open the original writer image with SQLite. Public output is only counts
and a checksum of the already-sanitized run index.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from compare_projection import compare_projection, FIXTURE
from verify_selected_replacement import verify, canonical_digest

PINS = {"verify_selected_replacement":"19320e942fd7179b2024cad8921f77e5f0550ccedc9e4da214e60d2dfc65d202",
        "compare_projection":"f3d1fda0983d5cc4b798e6e649e432e335976479effa17be2f8295b760163416"}
SEED = {"jsonl":"f74cabdbf39cece0a7b5fa845bedb72d0cf54e75f3ae088bbf2cecc0a229ce41", "sqlite":"6e52865e76026c14332cc5e651618141300fbc1279f33df7b9ed16ce82ae317a"}
BIRTH = {"jsonl":"859a64620e8765d996bfe6ce67246a9c8a29b42818b0518b3bc8f5fff6ddab3a",
         "sqlite":"b107399a8a2dc9e961f452e8f5b152d4b2c889688b21c52d71e93cc895501d08"}
W = "app_server::http::tests::migrated_text::socket::paired_process::replace_process::paired_sqlite_storage_workflowless_replacement_survives_close"
Z = "app_server::http::tests::migrated_text::socket::paired_process::workflow_replace::workflow_publishes_confirmed_compaction_through_modules"

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def sh(path):
    return sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("w","z"))
    p.add_argument("run", type=Path)
    p.add_argument("donor", type=Path)
    a=p.parse_args()
    case_name = Z if a.stage=="z" else W
    for mod,pin in PINS.items():
        need(sh(Path(sys.modules[mod].__file__))==pin,"oracle changed")
    index=a.run/"index.json"; data=read(index)
    need([r["cohort"] for r in data["results"]]==["jsonl","sqlite"],"cohort set differs")
    for result in data["results"]:
        cohort=result["cohort"]
        [case]=[d for d in a.run.glob(cohort+"-*") if d.is_dir()]
        report=(case/"private-native.log").read_text()
        need(bool(re.search(r"(?m)^test "+re.escape(case_name)+r" \.\.\. ok$",report)) and
             len(re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed;",report))==1,
             "exact native case is missing")
        sp=a.donor/cohort/"canonical-seed.stock-witness.json"
        need(sh(sp)==SEED[cohort],"not the independently pinned seed")
        seed=read(sp); en=read(case/"expected-before.json")
        need(result==read(case/"result.json") and sh(case/"expected-before.json")==result["input_expectations_sha256"],
             "stored result differs from run index")
        bp=a.donor/cohort/"verified-birth.stock-witness.json"
        need(sh(bp)==BIRTH[cohort],"birth receipt is not one of the trusted pairs")
        birth=read(bp)
        direct={k:birth[k] for k in ("scope","log_id","generation","session_id","base_seal_sha256")}
        need(birth["boundary"]=={"history_revision":2,"session_seq":0},"wrong synthetic birth boundary")
        direct.update(base_history_revision=2,seed_rows_sha256=canonical_digest(seed["conversation"]["messages"]),**FIXTURE)
        need(en==direct,"before-execution expectations differ from the original birth/seed")
        if a.stage=="z":
            route=read(case/"artifacts/workflow-replacement-route.json")
            need(route=={"workflow_calls":1,"verified_readback":True,"route":"/send"} and
                 type(route["workflow_calls"]) is int and route["verified_readback"] is True,
                 "missing selected ordinary send workflow witness")
        [cold]=(case/"qa-read-only-snapshot").glob("*/*/conversation.sqlite")
        cold=cold.resolve(strict=True)
        expected=dict(en,db_sha256=sh(cold))
        need(expected==read(case/"expected.json"),"sealed image or expectations changed")
        phys=verify(cold,seed["conversation"]["messages"],expected)
        live=compare_projection(cold,seed,expected,phys,(case/"artifacts/replacement-projection.json").resolve(strict=True))
        need(phys==result["sql"] and live==result["projection"], "recheck changed a recorded result")
    print(json.dumps(dict(stage=a.stage, rechecked_cohorts=2, matched_native_fields_each=7, index_sha256=sh(index)),sort_keys=True))

if __name__=="__main__":
    main()
