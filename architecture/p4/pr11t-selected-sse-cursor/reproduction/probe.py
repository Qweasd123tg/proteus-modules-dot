#!/usr/bin/env python3
"""Independent benign two-turn TCP admission, selected SSE, paged history and canonical views."""
import argparse
from contextlib import closing
import re
from pathlib import Path
from urllib.parse import urlencode

from loopback_probe import BoundPeer,canonical_text,canonical_uuid,json_digest,must,validate_conversation,validate_history,wait_json
from sse_reader import SSE,is_snapshot
from paged_history_probe import PagedHistory
from selected_cursor_probe import follow_pages,validate_tail
from selected_attach_probe import AttachReads
import time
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


IDS=["pr11r-async-first","pr11r-async-second"]


def settled(e,rid):
    if not is_snapshot(e):
        return False
    state=e["snapshot"]["execution"]
    last=state.get("last") or {}
    return state.get("active") is None and last.get("run_id")==rid and last.get("status")=="success"


def timeline(events,session,rows,tokens):
    frames=[e for _,e in events]
    must([e["type"] for e in frames]==["session_snapshot","execution_updated","session_snapshot",
                                        "execution_updated","session_snapshot"],
         "stream not precisely baseline, running1, settled1, running2, settled2")
    bases=[e["snapshot"] for e in frames[::2]]
    seq=[s["seq"] for s in bases]
    must(all(type(n) is int and n>=0 for n in seq) and seq[0]<seq[1]<seq[2] and
         len({s["stream_id"] for s in bases})==1 and bool(bases[0]["stream_id"]),"invalid stream identity/sequence")
    for s,r,token in zip(bases,rows,tokens,strict=True):
        must(s["session_id"]==session,"event names another session")
        validate_tail(s,r,token)
    must(bases[0]["execution"]=={"active":None,"last":None},"not idle seed")
    for j,rid in enumerate(IDS):
        running=frames[1+j*2]["execution"]["active"]
        must(running and running["run_id"]==rid and running["status"]=="running" and
             settled(frames[2+j*2],rid),"accepted run did not match active then terminal")
    return seq


def prove(a):
    t=wait_json(a.ready,15)
    session=canonical_uuid(a.session_id)
    rev=a.revision
    size=a.messages
    must(t["phase"]==a.phase=="two-turn" and t["session_id"]==session and t["seed_revision"]==rev and
         [t["send_text"],t["next_send_text"]]==INPUTS and t["allowed_origin"]==ORIGIN and
         t.get("selected_async_events_pair") is True and t.get("async_run_ids")==IDS and
         t.get("selected_paged_history_pair") is True,"not exact selected async fixture")
    alias=pure_alias(t["session_dir"]);must(alias==pure_alias(a.alias),"unselected fixture alias")
    peer=BoundPeer(t["origin"],t["token"],ORIGIN); qs=query(alias)
    conv,hist,ev="/conversation"+qs,"/history"+qs,"/events"+qs
    pages=PagedHistory(peer,alias)
    attaches=AttachReads(alias)
    from_cursor=[]
    attaches.read(peer,rev)
    views=[];displays=[]
    with closing(PersistentReader(peer,conv)) as reader:
        before,sock=reader.read();old=validate_conversation(before,session,rev,size)
        oldrows=peer.json("GET",hist);validate_history(oldrows,old)
        must(json_digest(old)==a.seed_messages_sha256,"wrong committed seed")
        views.append(old);displays.append(oldrows)
        pages.restricted()
        pages.observe(rev,oldrows)
        for path in ("/usage","/usage/latest"):
            peer.json("GET",path+qs,status=404)
        peer.json("GET",ev,status=401,auth=False)
        peer.json("GET",ev,status=403,origin="https://foreign.invalid")
        peer.json("GET","/events"+query(alias+".fixture-wrong"),status=a.wrong_read_status)
        refused=peer.json("POST","/send-async",dict(id="pr11r-other",text=INPUTS[0],session_dir=alias+".fixture-wrong"),status=a.wrong_send_status)
        must(refused["ok"] is False and refused.get("output") is None,"foreign alias was not refused")
        must(reader.read(sock)[0]==before and peer.json("GET",hist)==oldrows,"denied request changed selected session")
        # One subscriber drains while the other deliberately postpones application reads
        # until both turns settled. This does not claim server socket backpressure.
        with SSE(peer,ev) as live,SSE(peer,ev,defer_reads=True) as delayed:
            initial=live.until(is_snapshot)[1]["snapshot"]
            must(initial["execution"]==dict(active=None,last=None),"bad baseline")
            from_cursor.append(follow_pages(initial,oldrows,pages,pages.tokens[-1]))
            for i,(rid,text) in enumerate(zip(IDS,INPUTS),1):
                r=peer.json("POST","/send-async",dict(id=rid,text=text,session_dir=alias))
                must(r==dict(type="response",id=rid,ok=True,error=None,output=dict(accepted=True,queued=False,run_id=rid)),
                     "not an ordinary accepted unqueued response for this run")
                s=live.until(lambda e:settled(e,rid))[1]["snapshot"]
                v,_=reader.read(sock)
                ms=validate_conversation(v,session,rev+i,size+i*2)
                display=peer.json("GET",hist);validate_history(display,ms)
                must(ms[:-2]==views[-1] and display[:-2]==displays[-1],"stored text prefix changed")
                expected=f'Fake final answer. task="{text}"; context_chunks=0; tools=0'
                must(canonical_text(ms[-2])==text and canonical_text(ms[-1])==expected and
                     ms[-2]["role"]=="User" and ms[-1]["role"]=="Assistant","wrong exact two-turn model history")
                views.append(ms);displays.append(display)
                pages.observe(rev+i,display)
                attaches.read(peer,rev+i)
                from_cursor.append(follow_pages(s,display,pages,pages.tokens[-1]))
            delayed.start()
            delayed.until(lambda e:settled(e,IDS[-1]))
            seq=timeline(live.all(),session,displays,pages.tokens)
            must(timeline(delayed.all(),session,displays,pages.tokens)==seq and
                 [e for _,e in delayed.all()]==[e for _,e in live.all()],"delayed subscriber saw a different prefix")
            with SSE(peer,ev,previous=initial["seq"]) as fresh:
                _,baseline=fresh.until(is_snapshot)
                final=live.all()[-1][1]["snapshot"]; recon=baseline["snapshot"]
                must(settled(baseline,IDS[1]) and recon["session_id"]==session and
                     recon["stream_id"]==initial["stream_id"] and recon["seq"]>=seq[-1] and
                     recon["execution"]==final["execution"] and recon["transcript"]==final["transcript"] and
                     recon.get("history")==final.get("history"),
                     "reconnected baseline was not current settled turn")
                from_cursor.append(follow_pages(recon,displays[-1],pages,pages.tokens[-1]))
                time.sleep(.12)
                must(len(fresh.all())==1 and not fresh.ended and not live.ended and not delayed.ended and
                     len(live.all())==len(delayed.all())==5,"duplicate, stale or missing frames at idle")
            must(peer.json("GET",conv)==v and peer.json("GET",hist)==displays[-1],"fresh TCP read wrong final state")
    pages.recheck_final(displays[-1])
    paged_receipt=pages.receipt()
    atomic_new(a.ready.parent/"selected-paged-history.json",paged_receipt)
    receipt=dict(format="pr11r-selected-async-events/v1",session_dir=alias,revisions=[rev,rev+1,rev+2],
                 run_ids=IDS,terminal_revisions=[rev+1,rev+2])
    atomic_new(a.ready.parent/"selected-async-events.json",receipt)
    return dict(proof_format="pr11r-selected-async/v1",events_receipt_sha256=json_digest(receipt),
        paged_receipt_sha256=json_digest(paged_receipt),paging=pages.report(),
        session_id=session,seed_messages_sha256=a.seed_messages_sha256,distinct_accepted_run_ids=True,
        same_keepalive_tcp_for_canonical_revision_checks=True,matching_active_and_terminal_frames=True,
        canonical_history_sha256_by_revision=[json_digest(x) for x in views],
        display_history_sha256_by_revision=[json_digest(x) for x in displays],
        ordinary_valid_send_count=2,wrong_alias_did_not_change_views=True,public_usage_routes_unchanged_unavailable=True,
        revisions=receipt["revisions"],message_counts=[len(x) for x in views],
        selected_cursor=dict(attach_revisions=attaches.receipt()["revisions"],
                             direct_cursor_positions=from_cursor,
                             snapshot_before=[max(0,len(x)-50) for x in displays],
                             snapshot_tail_counts=[min(len(x),50) for x in displays],
                             delayed_revision_alignment=True, reconnect_cursor_unchanged=True),
        wire=dict(immediate_event_count=5,deferred_application_read_event_count=5,reconnected_baseline_count=1,
                  snapshot_sequences=seq,terminal_row_counts=list(map(len,displays[1:])),ordinary_stock_daemon=False))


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
