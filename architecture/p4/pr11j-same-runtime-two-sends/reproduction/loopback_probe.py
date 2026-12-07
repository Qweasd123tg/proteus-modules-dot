#!/usr/bin/env python3
"""Run one bounded normal Proteus request against a private IPv4 loopback libtest.

No credentials leave the peer, no proxies or redirects, no file paths from the
remote reply are opened. Keep the receipt path private; the generated summary
does not include the ready token, exact paths, or transcript contents.
"""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import time
import urllib.parse
import uuid

LIMIT = 2 << 20
FIXTURE_INPUT = "ordinary migrated hello"
FIXTURE_OUTPUT = "typed outcome, not context or transcript"
ORIGIN = re.compile(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})\Z")
RUN_ID = "pr11g-loopback-01"


def must(predicate, detail):
    if not predicate:
        raise AssertionError(detail)


def json_digest(value):
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()).hexdigest()


def canonical_uuid(value):
    must(isinstance(value, str) and str(uuid.UUID(value)) == value and uuid.UUID(value).int > 0,
         "expected canonical non-nil UUID")
    return value


def wait_json(path, timeout):
    deadline = time.monotonic() + timeout
    while not path.exists():
        must(time.monotonic() < deadline, "fixture did not publish listener rendezvous")
        time.sleep(.02)
    must(path.is_file() and not path.is_symlink(), "unexpected ready file type")
    with path.open("rb") as f:
        data = f.read(16384)
    must(len(data) < 16384, "listener rendezvous too large")
    return json.loads(data)


class BoundPeer:
    def __init__(self, origin, token, allowed_origin=None):
        address = ORIGIN.fullmatch(origin)
        must(address is not None and 0 < int(address[1]) < 65536, "expected a literal ephemeral IPv4 loopback origin")
        must(isinstance(token, str) and 10 <= len(token) <= 128 and re.fullmatch(r"[A-Za-z0-9._~+/-]+",token),
             "invalid fixture token")
        self.port = int(address[1])
        self.token = token
        self.allowed_origin = allowed_origin

    def request(self, method, path, value=None, *, auth=True, origin=None, accept="application/json", extra=None):
        must(path.startswith("/") and not path.startswith("//"), "only origin-form requests allowed")
        headers = {"Accept": accept}
        if auth:
            headers["Authorization"] = "Bearer " + self.token
        if origin is False:
            origin = None
        elif origin is None:
            origin = self.allowed_origin
        if origin is not None:
            headers["Origin"] = origin
        headers.update(extra or {})
        body = None
        if value is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(value,separators=(",",":")).encode()
        conn = http.client.HTTPConnection("127.0.0.1",self.port,timeout=8)
        try:
            conn.request(method,path,body,headers)
            return conn,conn.getresponse()
        except Exception:
            conn.close()
            raise

    def json(self, method, path, value=None, *, status=200, auth=True, origin=None):
        conn,r = self.request(method,path,value,auth=auth,origin=origin,extra={"Connection":"close"})
        try:
            must(r.status == status, f"{method} {path.split('?')[0]}: expected HTTP {status}, got {r.status}")
            must((r.getheader("Content-Type") or "").startswith("application/json"), "unexpected MIME")
            data = r.read(LIMIT+1)
            must(len(data) <= LIMIT, "JSON response too large")
            return json.loads(data)
        finally:
            r.close()
            conn.close()


def validate_conversation(view, session, rev, count):
    c=view["conversation"]
    source=view["source"]
    must(view["schema_version"]==1 and view["projection"]=="conversation" and source["harness"]=="proteus",
         "not the ordinary canonical conversation view")
    must(source["session_id"]==session and source["revision"]==rev and c["revision"]==rev,
         "conversation session or revision mismatch")
    msgs=c["messages"]
    must(len(msgs)==count and len({canonical_uuid(m["id"]) for m in msgs})==count,"expected unique canonical messages")
    for m in msgs:
        canonical_text(m)
    return msgs


def canonical_text(m):
    pieces=[]
    must(m["role"] in ("User","Assistant") and m["parts"],"fixture canonical input not plain conversation text")
    ids=[]
    for p in m["parts"]:
        ids.append(canonical_uuid(p["part_id"]))
        must(p["scope"]=="conversation" and set(p["payload"])=={"Text"},"fixture contains non-text part")
        pieces.append(p["payload"]["Text"]["text"])
    must(len(ids)==len(set(ids)),"duplicated canonical text part")
    return "".join(pieces)


def validate_history(rows, msgs):
    must(isinstance(rows,list) and len(rows)==len(msgs),"normal transcript does not preserve total rows")
    for row,m in zip(rows,msgs):
        must(row["message_id"]==m["id"] and row["role"]==m["role"].lower() and row["text"]==canonical_text(m)
             and row["streaming"] is False and row["tool"] is None and row["images"]==[],
             "display transcript diverges from canonical text/IDs")


def probe(a):
    ready=wait_json(a.ready, a.ready_timeout)
    host=ready.get("origin")
    if host is None:
        must(type(ready["port"]) is int and 0 < ready["port"] < 65536,"invalid fixture port")
        host="http://127.0.0.1:"+str(ready["port"])
    peer=BoundPeer(host,ready["token"],ready.get("allowed_origin"))
    alias=ready["session_dir"]
    must(isinstance(alias,str) and alias.startswith("/") and "\n" not in alias and "\r" not in alias,
         "fixture alias must be an absolute locator")
    session=canonical_uuid(a.session_id or ready["session_id"])
    must(ready["session_id"]==session and ready["seed_revision"]==a.base_revision and ready["send_text"]==a.input,
         "listener not paired with expected donor session/revision/input")
    must(ready["allowed_origin"]=="https://proteus-fixture.invalid","unexpected fixture Origin")
    qs="?"+urllib.parse.urlencode({"session_dir":alias})
    conv="/conversation"+qs
    hist="/history"+qs
    send=dict(id=RUN_ID,text=a.input,session_dir=alias)
    # Nothing here targets anything but the trusted, isolated single-session
    # fixture. Verify ordinary read contracts across separate TCP connections.
    before=peer.json("GET",conv)
    before_msgs=validate_conversation(before,session,a.base_revision,a.base_count)
    before_hist=peer.json("GET",hist)
    validate_history(before_hist,before_msgs)
    if a.seed_messages_sha256:
        must(json_digest(before_msgs)==a.seed_messages_sha256,"wrong external seed message pin")

    failures={}
    if not a.no_negatives:
        peer.json("GET",conv,status=401,auth=False)
        peer.json("GET",hist,status=403,origin="https://foreign.invalid")
        peer.json("GET","/history?"+urllib.parse.urlencode({"session_dir":alias+".not-admitted"}),status=400)
        peer.json("POST","/new-session",{},status=404)
        failures.update(conversation_no_token=401,history_foreign_origin=403,history_foreign_locator=400,new_session_unavailable=404)
        for label,value in (
            ("send_foreign_locator",{**send,"session_dir":alias+".not-admitted"}),
            ("send_unsupported_intent",{**send,"options":{"intent":"fixture-not-admitted"}}),
        ):
            response=peer.json("POST","/send",value)
            must(response["ok"] is False and response.get("output") is None,"rejected fixture command was accepted")
            failures[label]=True
        must(peer.json("GET",conv)==before and peer.json("GET",hist)==before_hist,
             "negative requests changed baseline conversation")
    reply=peer.json("POST","/send",send)
    must(reply["type"]=="response" and reply["ok"] is True,
         "ordinary /send did not settle successfully")
    out=reply["output"]
    must(out["text"]==a.output,"wire response not authoritative typed output")
    after=peer.json("GET",conv)
    after_msgs=validate_conversation(after,session,a.base_revision+1,a.base_count+2)
    must(after_msgs[:-2]==before_msgs,"exact canonical seed or oldest IDs changed")
    user,assistant=after_msgs[-2:]
    must(user["role"]=="User" and canonical_text(user)==a.input and assistant["role"]=="Assistant" and
         canonical_text(assistant)!=a.output,"durable plain message pair does not distinguish typed outcome")
    if a.assistant:
        must(canonical_text(assistant)==a.assistant,"wrong canonical model response")
    after_hist=peer.json("GET",hist)
    validate_history(after_hist,after_msgs)
    must(after_hist[:-2]==before_hist,"display prefix changed")
    if not a.no_negatives:
        duplicate=peer.json("POST","/send",{**send,"id":"pr11g-loopback-02"})
        must(duplicate["ok"] is False and duplicate.get("output") is None,"fixture accepted a second turn")
        failures["second_send_refused"]=True
    must(peer.json("GET",conv)==after and peer.json("GET",hist)==after_hist,
         "new client socket or rejected send changed settled read state")
    return dict(real_http_loopback=True, one_accepted_send=True, prior_revision=a.base_revision,
                final_revision=a.base_revision+1, prior_messages=a.base_count, final_messages=a.base_count+2,
                canonical_seed_exact_prefix=True, history_id_part_received_exactly=True,
                separate_http_connection_preserved_state=True,
                seed_messages_sha256=json_digest(before_msgs), final_messages_sha256=json_digest(after_msgs),
                final_history_view_sha256=json_digest(after_hist),
                session_id=session, model_call_counter_checked_by_this_client=False, rejected=failures)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ready",type=Path,required=True)
    p.add_argument("--result",type=Path,required=True)
    p.add_argument("--ready-timeout",type=float,default=45)
    p.add_argument("--session-id")
    p.add_argument("--base-revision",type=int,default=2)
    p.add_argument("--base-count",type=int,default=2)
    p.add_argument("--seed-messages-sha256")
    p.add_argument("--input",default=FIXTURE_INPUT)
    p.add_argument("--output",default=FIXTURE_OUTPUT)
    p.add_argument("--assistant", default='Fake final answer. task="ordinary migrated hello"; context_chunks=0; tools=0')
    p.add_argument("--no-negatives",action="store_true")
    a=p.parse_args()
    must(a.result.is_absolute() and a.result.parent.resolve(strict=True)==a.result.parent,
         "result must be in a trusted canonical artifact directory")
    result=probe(a)
    # Atomic marker for the test server; never overwrite an earlier result.
    temp=a.result.with_name(a.result.name+".incomplete")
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
