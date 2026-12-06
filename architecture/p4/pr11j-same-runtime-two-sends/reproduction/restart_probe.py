#!/usr/bin/env python3
"""Independent loopback client for the closed, continued single-session fixture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import urllib.parse

from loopback_probe import (
    BoundPeer, canonical_text, canonical_uuid, json_digest, must, validate_conversation,
    validate_history, wait_json,
)

FIRST_INPUT="ordinary migrated hello"
FIRST_OUTPUT="typed outcome, not context or transcript"
SECOND_INPUT="ordinary migrated followup"
SECOND_OUTPUT="typed followup outcome, not context or transcript"
ORIGIN="https://proteus-fixture.invalid"


def pinned(path, digest):
    must(path==path.resolve(strict=True) and path.is_file(),"canonical pinned input required")
    with path.open("rb") as f:
        b=f.read(32768)
    must(len(b)<32768 and hashlib.sha256(b).hexdigest()==digest,"external proof file SHA mismatch")
    return json.loads(b)


def expected(a):
    native=pinned(a.prior_native,a.prior_native_sha)
    client=pinned(a.prior_client,a.prior_client_sha)
    session=canonical_uuid(native["session_id"])
    must(native["birth_boundary"]=={"session_seq":0,"history_revision":2} and
         native["cold_boundary"]=={"session_seq":1,"history_revision":3} and
         client["session_id"]==session and
         client["prior_messages"]==2 and client["final_messages"]==4 and
         client["prior_revision"]==2 and client["final_revision"]==3 and
         client["one_accepted_send"] is True and client["real_http_loopback"] is True and
         client["final_messages_sha256"]==native["cold_history_messages_sha256"] and
         native["typed_output"]["text"]==FIRST_OUTPUT,
         "predecessor must be exact independently verified first TCP/cold commit")
    return native,client


def probe(a):
    native,prior=expected(a)
    ready=wait_json(a.ready,12)
    session=native["session_id"]
    must(ready["phase"]=="restart" and ready["session_id"]==session and ready["seed_revision"]==3
         and ready["send_text"]==SECOND_INPUT and ready["allowed_origin"]==ORIGIN,
         "rendezvous does not bind separately restarted fixture to exact old session")
    alias=ready["session_dir"]
    must(isinstance(alias,str) and alias.startswith("/") and "\r" not in alias and "\n" not in alias,
         "expected absolute test alias")
    peer=BoundPeer(ready["origin"],ready["token"],ORIGIN)
    qs="?"+urllib.parse.urlencode({"session_dir":alias})
    conv="/conversation"+qs
    hist="/history"+qs
    before=peer.json("GET",conv)
    prefix=validate_conversation(before,session,3,4)
    h0=peer.json("GET",hist)
    validate_history(h0,prefix)
    must(json_digest(prefix)==native["cold_history_messages_sha256"]==prior["final_messages_sha256"],
         "exact canonical first four messages not preserved after process restart")
    must(json_digest(h0)==prior["final_history_view_sha256"],"full /history display differs after process restart")
    must(canonical_text(prefix[-2])==FIRST_INPUT and prefix[-2]["role"]=="User" and
         prefix[-1]["role"]=="Assistant" and canonical_text(prefix[-1])!=FIRST_OUTPUT,
         "old canonical append is missing or confused with the first typed outcome")
    # Ordinary auth, Origin and exact selected alias before the one real write.
    peer.json("GET",conv,status=401,auth=False)
    peer.json("GET",hist,status=403,origin="https://foreign.invalid")
    peer.json("GET","/history?"+urllib.parse.urlencode({"session_dir":alias+".not-admitted"}),status=400)
    peer.json("POST","/new-session",{},status=404)
    cmd={"id":"pr11h-restart-followup","text":SECOND_INPUT,"session_dir":alias}
    for bad in ({**cmd,"session_dir":alias+".not-admitted"},{**cmd,"options":{"intent":"fixture-not-admitted"}}):
        denied=peer.json("POST","/send",bad)
        must(denied["ok"] is False and denied.get("output") is None,"out-of-scope second-process request accepted")
    must(peer.json("GET",conv)==before and peer.json("GET",hist)==h0,"rejected requests changed first committed view")
    accepted=peer.json("POST","/send",cmd)
    must(accepted["type"]=="response" and accepted["ok"] is True and
         accepted["id"]==cmd["id"] and accepted["output"]["text"]==a.second_output,
         "second /send did not return separately expected typed result")
    must(accepted["output"]["text"]!=native["typed_output"]["text"],
         "second /send replayed first typed result")
    after=peer.json("GET",conv)
    h1=peer.json("GET",hist)
    nested=validate_conversation(after,session,4,6)
    validate_history(h1,nested)
    must(nested[:4]==prefix and h1[:4]==h0,"new write did not preserve complete four-message prefix")
    next_user,next_assistant=nested[-2:]
    expected_model=f'Fake final answer. task="{SECOND_INPUT}"; context_chunks=0; tools=0'
    must(next_user["role"]=="User" and canonical_text(next_user)==SECOND_INPUT and
         next_assistant["role"]=="Assistant" and canonical_text(next_assistant)==expected_model and
         expected_model!=accepted["output"]["text"],"wrong second ordinary model content")
    for k in ("id","parts"):
        must(next_user[k]!=prefix[-2][k] and next_assistant[k]!=prefix[-1][k],"model/user reused previous data")
    denied=peer.json("POST","/send",{**cmd,"id":"pr11h-restart-third","text":"never admitted"})
    must(denied["ok"] is False and denied.get("output") is None,"test fixture admitted more than one new turn")
    must(peer.json("GET",conv)==after and peer.json("GET",hist)==h1,
         "fresh query connection changed settled state or a rejected command appended")
    return dict(test_only_tcp_restart=True,same_session_id=session,before_revision=3,after_revision=4,
                before_messages=4,after_messages=6,full_old_prefix_canonical_and_display_equal=True,
                before_canonical_sha256=json_digest(prefix),before_display_sha256=json_digest(h0),
                after_canonical_sha256=json_digest(nested),after_display_sha256=json_digest(h1),
                exact_distinct_typed_output=True,one_distinct_followup_accepted=True,third_send_refused=True,
                two_session_queries_after_separate_connections=True,expected_denials=7,
                prior_client_receipt_sha256=a.prior_client_sha,prior_native_receipt_sha256=a.prior_native_sha)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("ready","result","prior-native","prior-client"):
        p.add_argument("--"+k,type=Path,required=True)
    for k in ("prior-native-sha","prior-client-sha"):
        p.add_argument("--"+k,required=True)
    p.add_argument("--second-output",default=SECOND_OUTPUT)
    a=p.parse_args()
    must(a.result.parent.resolve(strict=True)==a.result.parent,"private canonical fixture artifact root required")
    result=probe(a)
    temp=a.result.with_name(a.result.name+".partial")
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"w") as f:
            f.write(json.dumps(result,indent=2,sort_keys=True)+"\n")
        os.link(temp,a.result,follow_symlinks=False)
    finally:
        temp.unlink()
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
