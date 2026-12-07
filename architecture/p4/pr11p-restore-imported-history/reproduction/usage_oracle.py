#!/usr/bin/env python3
"""Re-derive imported usage from eight pinned old typed physical records."""
import argparse
import json
import hashlib
from pathlib import Path

from loopback_probe import canonical_uuid,json_digest,must
from restart_probe import pinned

# Independent raw export SHA values for the unchanged PR10h/pr11e stock
# fixtures, separately from serde digests into the imported seed.
EXPORTS={
 "jsonl":"ed6b7f11012a3490d252f613b2743022179cebc1db28b4bf1a6b8be4af7a56f1",
 "sqlite":"e23641cddf6718f741d0ce0208bd504506c32981d3c4184cfcf5dfc99cf3f403",
}
EXPECTED_KINDS=["turn_opened","history_mutated","context_request_recorded","context_response_recorded",
                "model_request_recorded","model_response_recorded","history_mutated","turn_settled"]


def derive(export,seed):
    rows=export["rows"]
    manifest=export["manifest"]
    recs=[r["legacy_record"] for r in rows]
    must(manifest["legacy_records_included"] is True and manifest["source_last_seq"]==len(recs)==8 and
         manifest["source_history_revision"]==2 and manifest["history_messages"]==2 and
         all(r["session_seq"]==i and row["session_seq"]==i
             for i,(r,row) in enumerate(zip(recs,rows),1)),"not the exact selected old source revision/order")
    must([r["entry"]["kind"] for r in recs]==EXPECTED_KINDS and
         all(json_digest(r)==rows[i]["source_record_sha256"] for i,r in enumerate(recs)),
         "old canonical journal records or source checksums differ")
    full=hashlib.sha256("".join(row["source_record_sha256"] for row in rows).encode("ascii")).hexdigest()
    must(full==manifest["typed_records_sha256"],"old canonical typed-record aggregate mismatched")
    must(len({canonical_uuid(r["record_id"]) for r in recs})==8,"old physical identity repeated")

    turn=canonical_uuid(recs[0]["turn_id"])
    session=canonical_uuid(recs[0]["session_id"])
    must(all(r["session_id"]==session and r["turn_id"]==turn for r in recs) and session==manifest["session_id"],
         "old model request or outcome has foreign attribution")
    req,rep,last_history,settled=[r["entry"]["payload"] for r in recs[4:]]
    exchange=canonical_uuid(req["exchange_id"])
    must(rep["exchange_id"]==exchange and req["origin"]=="direct" and req["owner"]=={"owner":"workflow"} and
         req["request"]["model"]=={"provider":"fixed-fixture","model":"fixture"} and
         rep["outcome"]["status"]=="response" and settled["status"]=="success" and
         last_history["previous_revision"]==1 and last_history["new_revision"]==2,
         "old exchange shape, outcome or causal history changed")
    request=req["request"]; response=rep["outcome"]["response"]
    must(response["usage"] is None and response["finish_reason"]=="Stop",
         "source token usage must remain unknown, not zero or synthetic")
    model_usage=dict(exchange_id=exchange,turn_id=turn,model=request["model"],origin=req["origin"],
        started_at_ms=recs[4]["timestamp_ms"],finished_at_ms=recs[5]["timestamp_ms"],
        status="completed",finish_reason=response["finish_reason"],usage=response["usage"],
        message_count=len(request["messages"]),tool_count=len(request["tools"]),
        reasoning_effort=request["reasoning"]["effort"],max_output_tokens=request["limits"]["max_output_tokens"])
    last_rev=recs[7]["session_seq"]  # UsageProjection advances on TurnSettled; different history seq.
    usage=dict(session_id=session,revision=last_rev,latest_turn_id=turn,requests=[model_usage])
    must(seed["last_history_turn"]==recs[6]["turn_id"]==turn and seed["interrupted_turns"]==[] and
         seed["usage"]==usage and seed["conversation"]["revision"]=={"session_seq":8,"history_revision":2},
         "independent typed legacy usage reconstruction differs from supplied stock seed")
    return dict(source_known_historical_exchange_count=1,usage_prefix_revision=last_rev,
        original_history_revision=2,old_turn_id_sha256=json_digest(turn),old_usage_sha256=json_digest(usage),
        provider_usage_unknown_null=True,source_typed_records_sha256=manifest["typed_records_sha256"])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cohort",choices=EXPORTS,required=True)
    p.add_argument("--donor",type=Path,required=True)
    p.add_argument("--seed-sha",required=True)
    a=p.parse_args()
    export=pinned(a.donor/"ordered-export.json",EXPORTS[a.cohort])
    seed=pinned(a.donor/"canonical-seed.stock-witness.json",a.seed_sha)
    print(json.dumps(derive(export,seed),indent=2,sort_keys=True))

if __name__=="__main__":main()
