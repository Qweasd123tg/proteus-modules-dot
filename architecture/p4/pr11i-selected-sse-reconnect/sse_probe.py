#!/usr/bin/env python3
"""Independent external client for two opt-in synthetic, gated real TCP SSE paths.

All sockets use the private, exact IPv4 loopback peer and no proxy. Two pre-send
subscribers distinguish disconnect/reconnect from loss of the observer. The
only control write by this client is a new zero-byte file releasing the known
test barrier (and its private result marker), never a live store write.
"""
import argparse
import concurrent.futures
import contextlib
import json
import os
from pathlib import Path
import socket
import threading
import time
import urllib.parse

from loopback_probe import (
    BoundPeer, FIXTURE_INPUT, FIXTURE_OUTPUT, canonical_text, canonical_uuid,
    json_digest, must, validate_conversation, validate_history, wait_json,
)

RUN_ID="pr11i-local-sse-turn"
ORIGIN="https://proteus-fixture.invalid"
PHASES=("sse-recovered","sse-unknown")
LIMIT=2 << 20


class SSE:
    def __init__(self,peer,path,*,previous=None):
        headers={} if previous is None else {"Last-Event-ID":str(previous)}
        self.conn,self.response=peer.request("GET",path,accept="text/event-stream",extra=headers)
        must(self.response.status==200 and self.response.getheader("Content-Type")=="text/event-stream"
             and self.response.getheader("Cache-Control")=="no-cache",
             f"expected ordinary SSE envelope, got HTTP {self.response.status}")
        self.cv=threading.Condition()
        self.events=[]
        self.connected=False
        self.ended=False
        self.error=None
        self.stopping=False
        self.thread=threading.Thread(target=self.read,name="fixture-sse",daemon=True)
        self.thread.start()

    def read(self):
        size=0
        fields=[]
        tag=None
        try:
            while True:
                line=self.response.readline(LIMIT+1)
                if not line:
                    break
                size+=len(line)
                must(size<LIMIT,"received oversized fixture stream")
                line=line.rstrip(b"\r\n")
                if line==b": connected":
                    self.connected=True
                elif line.startswith(b":"):
                    continue
                elif line.startswith(b"event:"):
                    tag=line[6:].strip()
                elif line.startswith(b"data:"):
                    fields.append(line[5:].lstrip(b" "))
                elif not line and fields:
                    must(self.connected and tag==b"output","wrong ordinary SSE frame type or missing connected frame")
                    msg=json.loads(b"\n".join(fields))
                    fields=[]
                    tag=None
                    must(msg.get("type")=="event","unexpected stdio/SSE error response")
                    e=msg["event"]
                    must(e.get("type") in ("session_snapshot","turn_output","execution_updated"),
                         "test stream leaked a Global, Runtime, or provisional event")
                    with self.cv:
                        self.events.append((time.monotonic_ns(),e))
                        self.cv.notify_all()
        except Exception as err:
            with self.cv:
                if not self.stopping:
                    self.error=err
        finally:
            try:
                self.response.close()
                self.conn.close()
            finally:
                with self.cv:
                    self.ended=True
                    self.cv.notify_all()

    def until(self,pred,timeout=3.5):
        def any_match():
            return next(((t,e) for t,e in self.events if pred(e)),None)
        with self.cv:
            ready=self.cv.wait_for(lambda: any_match() is not None or self.ended or self.error,timeout=timeout)
            if not ready or any_match() is None:
                raise AssertionError(f"required SSE frame missing: {[e['type'] for _,e in self.events]}; "
                                     f"ended={self.ended}; error={type(self.error).__name__ if self.error else None}")
            return any_match()

    def all(self):
        with self.cv:
            must(self.error is None,"SSE reader error")
            return list(self.events)

    def wait_closed(self):
        with self.cv:
            must(self.cv.wait_for(lambda:self.ended,timeout=3.5) and self.error is None,
                 "unknown fixture stream did not cleanly close at terminal error")

    def close(self):
        with self.cv:
            self.stopping=True
        with contextlib.suppress(OSError,AttributeError):
            self.conn.sock.shutdown(socket.SHUT_RDWR)
        self.thread.join(timeout=1)
        self.conn.close()
        must(not self.thread.is_alive(),"SSE client did not disconnect")

    def __enter__(self):
        return self

    def __exit__(self,*_):
        self.close()


def is_snapshot(e):
    return e["type"]=="session_snapshot"


def last_update(e):
    return e.get("execution",{}).get("last")


def success(e):
    return e["type"]=="turn_output" or (
        e["type"]=="execution_updated" and last_update(e) is not None and last_update(e)["status"]=="success"
    ) or (
        is_snapshot(e) and e["snapshot"]["execution"]["last"] is not None
        and e["snapshot"]["execution"]["last"]["status"]=="success"
    )


def settled_snapshot(e):
    return is_snapshot(e) and e["snapshot"]["execution"]["last"] is not None


def stable_before(snap,session,rows):
    must(snap["session_id"]==session and snap["transcript"]==rows and
         snap["execution"]["active"] is None and snap["execution"]["last"] is None and
         isinstance(snap["stream_id"],str) and snap["stream_id"] and type(snap["seq"]) is int,
         "initial SSE snapshot differs from exact prior committed HTTP history")


def no_publication_before(stream,initial,end=None):
    selected=[(t,e) for t,e in stream.all() if end is None or t<end]
    must(selected and all(is_snapshot(e) and e["snapshot"]==initial for _,e in selected),
         "existing SSE connection advanced or leaked authoritative/provisional facts before release")


def confirm_snapshot(snap,session,initial,rows):
    last=snap["execution"]["last"]
    must(snap["session_id"]==session and snap["stream_id"]==initial["stream_id"] and snap["seq"]>initial["seq"]
         and snap["transcript"]==rows and snap["execution"]["active"] is None and
         last["run_id"]==RUN_ID and last["status"]=="success","confirmed snapshot wrong identity, run, cursor or committed rows")


def probe(a):
    ready=wait_json(a.ready,12)
    session=canonical_uuid(a.session_id)
    must(ready["phase"]==a.phase and ready["sse"] is True and ready["session_id"]==session
         and ready["allowed_origin"]==ORIGIN and ready["seed_revision"]==2 and ready["send_text"]==FIXTURE_INPUT,
         "listener fixture does not match selected phase and independently pinned donor")
    alias=ready["session_dir"]
    must(isinstance(alias,str) and alias.startswith("/") and "\r" not in alias and "\n" not in alias,
         "expected exact absolute fixture alias")
    peer=BoundPeer(ready["origin"],ready["token"],ORIGIN)
    q="?"+urllib.parse.urlencode({"session_dir":alias})
    evt="/events"+q
    hist="/history"+q
    conv="/conversation"+q
    cmd={"id":RUN_ID,"text":FIXTURE_INPUT,"session_dir":alias}
    before=peer.json("GET",conv)
    old=validate_conversation(before,session,2,2)
    h0=peer.json("GET",hist)
    validate_history(h0,old)
    must(json_digest(old)==a.seed_messages_sha256,"initial transport has wrong exact old messages")
    peer.json("GET",evt,status=401,auth=False)
    peer.json("GET",evt,status=403,origin="https://foreign.invalid")
    peer.json("GET","/events?"+urllib.parse.urlencode({"session_dir":alias+".not-admitted"}),status=400)
    # Two real subscriptions. First is disconnected under the gate while second
    # stays connected to witness delivery only after the terminal is confirmed.
    with SSE(peer,evt) as first, SSE(peer,evt) as monitor, concurrent.futures.ThreadPoolExecutor(max_workers=1) as jobs:
        init=first.until(is_snapshot)[1]["snapshot"]
        old_monitor=monitor.until(is_snapshot)[1]["snapshot"]
        stable_before(init,session,h0)
        stable_before(old_monitor,session,h0)
        must(init["stream_id"]==old_monitor["stream_id"],"test streams are not the same selected runtime")
        send=jobs.submit(peer.json,"POST","/send",cmd)
        hold=wait_json(a.ready.with_name("terminal-held.json"),3.5)
        must(hold=={"phase":"physically_committed_response_not_delivered"},
             "native fixture did not report exact durable/held terminal boundary")
        must(not send.done(),"pending HTTP response completed before terminal readback")
        no_publication_before(first,init)
        first.close()
        # A fresh SSE subscription while authority is unknown must receive a
        # bounded refusal (NOT an active/provisional or fabricated snapshot).
        for path in (evt,hist,conv):
            peer.json("GET",path,status=409)
        time.sleep(.12)
        must(not send.done(),"pending HTTP response resolved while release remained held")
        no_publication_before(monitor,old_monitor)
        release=a.ready.with_name("release-terminal")
        t_release=time.monotonic_ns()
        fd=os.open(release,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        os.close(fd)
        result=send.result(timeout=6)
        must(result["type"]=="response" and result["id"]==RUN_ID,"wire reply lacks admitted send identity")
        out=dict(test_only_true_tcp_sse=True,same_session_id=session,phase=a.phase,
                 stream_output_projection=a.projection,seed_history_revision=2,seed_canonical_sha256=json_digest(old),seed_display_sha256=json_digest(h0),
                 disconnected_first_stream_while_ack_held=True,held_fresh_stream_409=True,held_warm_read_409=True,
                 no_existing_stream_progress_before_release=True,
                 physical_commit_marker_before_release=True,auth_401_origin_403_foreign_alias_400=True)
        if a.phase=="sse-recovered":
            must(result["ok"] is True and result["output"]["text"]==FIXTURE_OUTPUT,
                 "confirmed readback did not return typed ordinary result")
            frame_time,frame=monitor.until(lambda e:e["type"]=="turn_output")
            wire_output=result["output"]
            expected_stream=(dict(wire_output,metadata=dict(wire_output["metadata"],secret="[REDACTED]"))
                             if a.projection=="redacted" else wire_output)
            must(frame_time>=t_release and frame["output"]==expected_stream and
                 (a.projection!="redacted" or wire_output["metadata"]["secret"]=="test-only-secret"),
                 "authoritative stream output missing, early, or differs from intended output projection")
            final_time,final=monitor.until(settled_snapshot)
            must(final_time>=frame_time,"confirmed snapshot appeared before authoritative terminal")
            snapshot=final["snapshot"]
            after=peer.json("GET",conv)
            h1=peer.json("GET",hist)
            messages=validate_conversation(after,session,3,4)
            validate_history(h1,messages)
            must(messages[:2]==old and h1[:2]==h0 and messages[-2]["role"]=="User" and
                 canonical_text(messages[-2])==FIXTURE_INPUT and messages[-1]["role"]=="Assistant" and
                 canonical_text(messages[-1])=='Fake final answer. task="ordinary migrated hello"; context_chunks=0; tools=0',
                 "authoritative recovered history diverges from known logical append")
            confirm_snapshot(snapshot,session,old_monitor,h1)
            with SSE(peer,evt,previous=init["seq"]) as fresh:
                reconnect=fresh.until(settled_snapshot)[1]["snapshot"]
                confirm_snapshot(reconnect,session,init,h1)
                must(reconnect["seq"]>=snapshot["seq"] and reconnect["execution"]==snapshot["execution"],
                     "reconnect did not yield current settled cursor and outcome")
                time.sleep(.1)
                must(all(is_snapshot(e) and e["snapshot"]==reconnect for _,e in fresh.all()),
                     "reconnect replayed deltas or authoritative old turn output")
            events=monitor.all()
            must(sum(e["type"]=="turn_output" for _,e in events)==1 and
                 sum(settled_snapshot(e) for _,e in events)==1,"duplicate stream terminal or settled snapshot")
            no_publication_before(monitor,old_monitor,t_release)
            out.update(authoritative_success_frames=1,confirmed_snapshot_frames=1,confirmed_live_history_revision=3,
                       confirmed_canonical_sha256=json_digest(messages),confirmed_display_sha256=json_digest(h1),
                       final_reconnect_snapshot_only=True,
                       exact_output_matches_sync=a.projection=="raw",
                       exact_redacted_stream_projection=a.projection=="redacted")
        else:
            must(result["ok"] is False and result.get("output") is None and result.get("error"),
                 "unavailable readback pretended success")
            error_time,error=monitor.until(lambda e:
                e["type"]=="execution_updated" and last_update(e) is not None and last_update(e)["status"]=="error")
            must(error_time>=t_release and last_update(error)["run_id"]==RUN_ID and
                 error["execution"]["active"] is None and last_update(error).get("error") and
                 (a.projection!="redacted" or last_update(error)["error"]=="Selected turn was not confirmed"),
                 "unknown stream terminal recovery has wrong session run/state")
            monitor.wait_closed()
            frames=monitor.all()
            must(not any(success(e) for _,e in frames)
                 and sum(e["type"]=="execution_updated" for _,e in frames)==1
                 and not any(settled_snapshot(e) for _,e in frames),"unknown stream leaked success or advanced snapshot")
            no_publication_before(monitor,old_monitor,t_release)
            for path in (evt,hist,conv):
                peer.json("GET",path,status=409)
            out.update(authoritative_success_frames=0,confirmed_snapshot_frames=0,
                       stream_error_and_clean_close=True,fresh_stream_and_warm_reads_stay_409=True,
                       generic_stream_error_only=a.projection=="redacted")
        return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ready",type=Path,required=True)
    p.add_argument("--result",type=Path,required=True)
    p.add_argument("--session-id",required=True)
    p.add_argument("--seed-messages-sha256",required=True)
    p.add_argument("--phase",choices=PHASES,required=True)
    p.add_argument("--projection",choices=("raw","redacted"),default="raw")
    a=p.parse_args()
    must(a.ready.parent==a.ready.parent.resolve(strict=True)==a.result.parent
         and a.ready.name=="ready.json" and a.result.name=="client-done",
         "expected separate canonical private artifact root")
    report=probe(a)
    temp=a.result.with_name("client-done.partial")
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"w") as f:
            f.write(json.dumps(report,indent=2,sort_keys=True)+"\n")
        os.link(temp,a.result,follow_symlinks=False)
    finally:
        temp.unlink()
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    main()
