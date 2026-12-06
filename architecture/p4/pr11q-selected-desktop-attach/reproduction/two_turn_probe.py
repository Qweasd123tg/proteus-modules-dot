#!/usr/bin/env python3
"""External ordinary HTTP acceptance for two test-only Turns in one runtime.

The same open TCP connection observes canonical history at revisions 2, 3
and 4; independent ordinary request sockets exercise /send and /history.
No socket service other than the pinned literal 127.0.0.1 rendezvous, no
application/runtime imports, and no source/SQLite access from this client.
"""
import argparse
from contextlib import closing
import hashlib
import http.client
import json
import os
from pathlib import Path
import time
import urllib.parse

from loopback_probe import (
    BoundPeer, LIMIT, canonical_text, canonical_uuid, json_digest,
    must, validate_conversation, validate_history, wait_json,
)
from restart_probe import FIRST_INPUT,FIRST_OUTPUT,SECOND_INPUT,SECOND_OUTPUT,ORIGIN

INPUTS=[FIRST_INPUT,SECOND_INPUT]
OUTPUTS=[FIRST_OUTPUT,SECOND_OUTPUT]


def atomic_new(path,body):
    tmp=path.with_name(path.name+".partial")
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"w") as f:
            f.write(json.dumps(body,indent=2,sort_keys=True)+"\n")
        os.link(tmp,path,follow_symlinks=False)
    finally:
        tmp.unlink()


def observe(directory,stage,revision):
    if directory is None:
        return
    must(directory==directory.resolve(strict=True) and directory.is_dir() and
         not directory.stat().st_mode&0o077,"lease hook requires distinct private host directory")
    event=directory/f"phase-{stage}.json"
    ack=event.with_suffix(".ack")
    must(not ack.exists(),"lease pre-observation marker already exists")
    atomic_new(event,{"phase":stage,"history_revision":revision})
    stop=time.monotonic()+3
    while not ack.exists():
        must(time.monotonic()<stop,"lease spot check did not acknowledge in time")
        time.sleep(.01)
    must(ack.is_file() and not ack.is_symlink() and ack.stat().st_size==0,"invalid lease observation marker")


class PersistentReader:
    def __init__(self,peer,target):
        self.target=target
        self.conn=http.client.HTTPConnection("127.0.0.1",peer.port,timeout=4)
        self.headers={"Authorization":"Bearer "+peer.token,"Origin":ORIGIN,
                      "Accept":"application/json","Connection":"keep-alive"}

    def read(self,expected=None):
        previous=self.conn.sock
        self.conn.request("GET",self.target,headers=self.headers)
        with closing(self.conn.getresponse()) as response:
            must(response.status==200 and not response.will_close and
                 response.getheader("Content-Type")=="application/json","read is not persistent ordinary HTTP")
            raw=response.read(LIMIT+1)
            must(len(raw)<=LIMIT,"test canonical JSON too large")
        current=self.conn.sock
        must(current is not None and (previous is None or current is previous) and
             (expected is None or current is expected),
             "canonical reads did not use one still-open TCP connection")
        return json.loads(raw),current

    def close(self):
        self.conn.close()


def probe(a):
    ready=wait_json(a.ready,12)
    session=canonical_uuid(a.session_id)
    must(ready.get("phase")=="two-turn" and ready["session_id"]==session and ready["seed_revision"]==2 and
         [ready.get("send_text"),ready.get("next_send_text")]==INPUTS and ready["allowed_origin"]==ORIGIN,
         "listener does not match exact same-runtime two-turn fixture")
    alias=ready["session_dir"]
    must(isinstance(alias,str) and alias.startswith("/") and "\r" not in alias and "\n" not in alias,
         "test fixture alias invalid")
    peer=BoundPeer(ready["origin"],ready["token"],ORIGIN)
    q="?"+urllib.parse.urlencode({"session_dir":alias})
    conv="/conversation"+q
    hist="/history"+q
    views=[];displays=[];seen=[]
    with closing(PersistentReader(peer,conv)) as persistent:
        v,held=persistent.read()
        old=validate_conversation(v,session,2,2)
        old_display=peer.json("GET",hist)
        validate_history(old_display,old)
        must(json_digest(old)==a.seed_messages_sha256,"old history is not exact pinned stock seed")
        views.append(old);displays.append(old_display)
        peer.json("GET",conv,status=401,auth=False)
        peer.json("GET",hist,status=403,origin="https://foreign.invalid")
        peer.json("GET","/history?"+urllib.parse.urlencode({"session_dir":alias+".foreign"}),status=400)
        peer.json("POST","/new-session",{},status=404)
        observe(a.observation_dir,0,2)
        for ordinal,(input_text,result_text) in enumerate(zip(INPUTS,OUTPUTS),1):
            request={"id":f"pr11j-same-runtime-{ordinal}","text":input_text,"session_dir":alias}
            if ordinal==1:
                refused=peer.json("POST","/send",{**request,"session_dir":alias+".foreign","id":"wrong-location"})
                must(refused["ok"] is False and refused.get("output") is None,"foreign staged locator was accepted")
            else:
                refused=peer.json("POST","/send",{**request,"options":{"permission_mode":"plan"},"id":"wrong-mode"})
                must(refused["ok"] is False and refused.get("output") is None and refused.get("error"),
                     "second-turn override drifted from admitted normal profile")
                unchanged,_=persistent.read(held)
                must(unchanged==v and peer.json("GET",hist)==displays[-1],
                     "declined permission override changed the first committed turn")
            reply=peer.json("POST","/send",request)
            must(reply["type"]=="response" and reply["id"]==request["id"] and reply["ok"] is True and
                 reply["output"]["text"]==result_text,"ordinary /send output is not its exact distinct typed result")
            seen.append(reply["output"])
            v,_=persistent.read(held)
            revision=2+ordinal
            messages=validate_conversation(v,session,revision,2+2*ordinal)
            display=peer.json("GET",hist)
            validate_history(display,messages)
            must(messages[:-2]==views[-1] and display[:-2]==displays[-1],"saved canonical/display prefix changed")
            m1,m2=messages[-2:]
            model_text=f'Fake final answer. task="{input_text}"; context_chunks=0; tools=0'
            must(m1["role"]=="User" and canonical_text(m1)==input_text and m2["role"]=="Assistant"
                 and canonical_text(m2)==model_text and model_text!=result_text,"wrong exact new user/model pair")
            views.append(messages);displays.append(display)
            observe(a.observation_dir,ordinal,revision)
            if ordinal==1:
                repeat=peer.json("POST","/send",request)
                must(repeat["ok"] is False and repeat.get("output") is None and repeat.get("error"),
                     "repeat of first same-id request was not refused")
                again,_=persistent.read(held)
                must(again==v and peer.json("GET",hist)==display,"declined duplicate changed first history")
        must(seen[0]["text"]!=seen[1]["text"],"second ordinary response duplicated first result")
        if a.expect_third_refused:
            extra=peer.json("POST","/send",{"id":"pr11j-no-third","text":"third request outside fixture bound","session_dir":alias})
            must(extra["ok"] is False and extra.get("output") is None,"test scope accepted a third send")
        actual,_=persistent.read(held)
        must(actual==v and peer.json("GET",conv)==v and peer.json("GET",hist)==displays[-1],
             "new independent socket or bounded refused request changed final canonical/display view")
    return dict(test_only_two_turn_tcp_same_session=True,session_id=session,single_persistent_tcp_across_two_turns=True,
                observed_revisions=[2,3,4],observed_message_counts=[2,4,6],
                canonical_history_sha256_by_revision=[json_digest(x) for x in views],
                display_history_sha256_by_revision=[json_digest(x) for x in displays],
                both_exact_distinct_typed_outputs=True,fixed_profile_override_and_foreign_alias_refused=True,
                first_request_id_repeat_refused_before_followup=True,
                third_send_refused=a.expect_third_refused,independent_phase_observer=a.observation_dir is not None,
                no_restarts_or_reopen_requests_by_client=True,no_sse_checked=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ready",type=Path,required=True)
    p.add_argument("--result",type=Path,required=True)
    p.add_argument("--session-id",required=True)
    p.add_argument("--seed-messages-sha256",required=True)
    p.add_argument("--observation-dir",type=Path)
    p.add_argument("--expect-third-refused",action="store_true")
    a=p.parse_args()
    must(a.ready.parent==a.ready.parent.resolve(strict=True)==a.result.parent and
         a.ready.name=="ready.json" and a.result.name=="client-done",
         "expected exact controlled private artifact directory")
    if a.observation_dir:
        must(a.ready.parent not in (a.observation_dir,*a.observation_dir.parents),
             "lease observation directory must remain outside native artifact mount")
    proof=probe(a)
    atomic_new(a.result,proof)
    print(json.dumps(proof,sort_keys=True))


if __name__=="__main__":
    main()
