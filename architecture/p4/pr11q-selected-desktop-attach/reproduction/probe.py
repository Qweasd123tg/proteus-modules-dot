#!/usr/bin/env python3
"""Independent, bounded HTTP acceptance for the explicitly selected native test.

The only authority is a private rendezvous with a literal bound 127.0.0.1
ephemeral origin, exact pinned session identity, and known synthetic inputs.
Writes exactly two valid test /send requests. No producer or SQLite imports.
"""
import argparse
from contextlib import closing
import re
from pathlib import Path
from urllib.parse import urlencode

from loopback_probe import BoundPeer,canonical_text,canonical_uuid,json_digest,must,validate_conversation,validate_history,wait_json
from selected_attach_probe import AttachReads
from restart_probe import ORIGIN
from two_turn_probe import INPUTS,OUTPUTS,PersistentReader,atomic_new

ALIAS="/artifacts/workspace/admitted-text"


def pure_alias(value):
    must(isinstance(value,str) and len(value)<=240 and
         re.fullmatch(r"/[A-Za-z0-9_./-]+",value) is not None and
         all(x not in ("",".","..") for x in value[1:].split("/")),
         "invalid controlled synthetic alias")
    return value


def query(alias):
    return "?"+urlencode({"session_dir":alias})


def prove(a):
    t=wait_json(a.ready,15)
    a_session=canonical_uuid(a.session_id)
    a_revision=a.revision
    initial=a.messages
    must(t.get("phase")==a.phase and t["session_id"]==a_session and t["seed_revision"]==a_revision and
         [t["send_text"],t["next_send_text"]]==INPUTS and t["allowed_origin"]==ORIGIN,
         "not the exact pinned native selected listener")
    must(t.get("selected_desktop_attach_pair") is True,"not the selected two-route fixture")
    alias=pure_alias(t["session_dir"])
    observed=AttachReads(alias)
    must(alias==pure_alias(a.alias),"listener received an unselected fixture alias")
    foreign=alias+".fixture-wrong"
    peer=BoundPeer(t["origin"],t["token"],ORIGIN)
    conversation="/conversation"+query(alias)
    history="/history"+query(alias)
    views=[];displays=[];outputs=[]
    with closing(PersistentReader(peer,conversation)) as reader:
        before,sock=reader.read()
        current=validate_conversation(before,a_session,a_revision,initial)
        visible=peer.json("GET",history)
        validate_history(visible,current)
        must(json_digest(current)==a.seed_messages_sha256,"actual socket starts from different durable seed")
        views.append(current);displays.append(visible)
        observed.read(peer,a_revision)
        before_check,_=reader.read(sock)
        must(before_check==before and peer.json("GET",history)==visible,"initial attach changed conversation or history")
        peer.json("GET",conversation,auth=False,status=401)
        peer.json("POST","/send",dict(id="pr11o-no-auth",text=INPUTS[0],session_dir=alias),auth=False,status=401)
        peer.json("GET",history,origin="https://foreign.invalid",status=403)
        peer.json("GET","/usage"+query(alias),status=404)
        peer.json("GET","/usage/latest"+query(alias),status=404)

        peer.json("GET","/history"+query(foreign),status=a.wrong_read_status)
        refused=peer.json("POST","/send",dict(id="pr11o-foreign-test-alias",text=INPUTS[0],session_dir=foreign),
                          status=a.wrong_send_status)
        if a.wrong_send_status==200:
            must(refused["ok"] is False and refused.get("output") is None,
                 "wrong alias was not denied by the ordinary /send")
        after_bad,_=reader.read(sock)
        must(before==after_bad and peer.json("GET",history)==visible,
             "denied alias changed the visible selected session")

        for step,(text,result_text) in enumerate(zip(INPUTS,OUTPUTS),1):
            req=dict(id="pr11o-selected-text-"+str(step),text=text,session_dir=alias)
            res=peer.json("POST","/send",req)
            must(res["type"]=="response" and res["id"]==req["id"] and res["ok"] is True and
                 res["output"]["text"]==result_text,"normal /send did not return its bound typed outcome")
            outputs.append(res["output"]["text"])
            v,_=reader.read(sock)
            messages=validate_conversation(v,a_session,a_revision+step,initial+2*step)
            display=peer.json("GET",history)
            validate_history(display,messages)
            must(messages[:-2]==views[-1] and display[:-2]==displays[-1],
                 "existing canonical or display prefix altered")
            model=f'Fake final answer. task="{text}"; context_chunks=0; tools=0'
            u,m=messages[-2:]
            must(u["role"]=="User" and canonical_text(u)==text and m["role"]=="Assistant" and
                 canonical_text(m)==model and model!=result_text,
                 "durable model history did not retain the exact different typed outcome boundary")
            observed.read(peer,a_revision+step)
            after_check,_=reader.read(sock)
            must(after_check==v and peer.json("GET",history)==display,"settled attach changed conversation or history")
            views.append(messages);displays.append(display)
        fresh=peer.json("GET",conversation)
        peer.json("GET","/usage"+query(alias),status=404)
        peer.json("GET","/usage/latest"+query(alias),status=404)
        must(outputs[0]!=outputs[1] and fresh==v and peer.json("GET",history)==display,
             "distinct results or committed snapshot disappeared on fresh TCP connection")
    attach=observed.receipt()
    atomic_new(a.ready.parent/"selected-desktop-attach.json",attach)
    return dict(attach_receipt_sha256=json_digest(attach),proof_format="pr11p-selected-loopback/v1",native_fixture_phase=a.phase,
        session_id=a_session,seed_messages_sha256=a.seed_messages_sha256,
        same_keepalive_tcp_for_canonical_revision_checks=True,
        revisions=[a_revision,a_revision+1,a_revision+2],message_counts=[initial,initial+2,initial+4],
        canonical_history_sha256_by_revision=[json_digest(v) for v in views],
        display_history_sha256_by_revision=[json_digest(v) for v in displays],
        expected_distinct_outputs_returned=True,ordinary_valid_send_count=2,
        wrong_read_status=a.wrong_read_status,wrong_send_status=a.wrong_send_status,
        wrong_alias_did_not_change_views=True,http_get_auth_missing_status=401,http_post_auth_missing_status=401,http_foreign_origin_status=403,
        independent_new_connection_final_same=True,sse_checked=False,
        no_inferred_stock_production_switch=True,public_usage_routes_unchanged_unavailable=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ready",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--session-id",required=True)
    p.add_argument("--seed-messages-sha256",required=True)
    p.add_argument("--phase",required=True)
    p.add_argument("--alias",default=ALIAS)
    p.add_argument("--revision",type=int,default=2)
    p.add_argument("--messages",type=int,default=2)
    p.add_argument("--wrong-read-status",type=int,choices=(400,404),default=400)
    p.add_argument("--wrong-send-status",type=int,choices=(200,400,404),default=200)
    a=p.parse_args()
    must(a.ready.name=="ready.json" and a.out.name=="client-done" and a.ready.parent==a.out.parent and
         a.ready.parent==a.ready.parent.resolve(strict=True) and not a.ready.parent.stat().st_mode&0o077 and
         not a.out.exists(), "unexpected native/client artifact path or reuse")
    result=prove(a)
    atomic_new(a.out,result)
    print(json_digest(result),flush=True)

if __name__=="__main__":
    main()
