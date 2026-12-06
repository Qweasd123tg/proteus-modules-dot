#!/usr/bin/env python3
"""Passive checker for approved synthetic Conversation v0 payload captures.

Reads the JSON data at the unary payload boundary, not IPC frames or child
processes. This is an independent comparison against the locked DTO proposal,
not proof that current Core/Modules support it. Worker-generation and public
envelope admission must be verified separately on the real paired transport.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import uuid

CAP=1048576
FRAME=8<<20
MAX_NUMBER=2**63-1
MAX_FACTS=4096
HEX=re.compile(r"[0-9a-f]{64}\Z")
BINDING=("scope","log_id","session_id","incarnation")
OWNER=("opened_id","execution_id","terminal_operation_id")


def need(value,reason):
    if not value:
        raise ValueError(reason)


def obj(v,ks):
    need(type(v) is dict and set(v)==set(ks),"unexpected exact object members")


def strict_json(raw):
    def unique(pairs):
        d=dict(pairs)
        need(len(d)==len(pairs),"duplicate JSON members")
        return d
    v=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    need(type(v) is dict,"expected object payload")
    return v


def file_value(p):
    need(p==p.resolve(strict=True) and p.is_file(),"expected canonical private capture")
    with p.open("rb") as f:
        raw=f.read(FRAME+1)
    need(0<len(raw)<=FRAME,"captured payload outside v3 default byte cap")
    return strict_json(raw)


def uid(s):
    need(type(s) is str,"UUID must be text")
    u=uuid.UUID(s)
    need(u.int and str(u)==s,"invalid canonical non-nil UUID")


def ids(v,key):
    obj(v,key)
    for k in key:
        uid(v[k])
    if key==OWNER:
        need(len(set(v.values()))==3,"attempt identities must differ")


def n(v):
    need(type(v) is int and 0<=v<=MAX_NUMBER,"counter outside SQLite signed range")
    return v


def digest(s):
    need(type(s) is str and HEX.fullmatch(s),"expected lowercase 64-hex digest")


def boundary(v):
    obj(v,("session_seq","history_revision"))
    return n(v["session_seq"]),n(v["history_revision"])


def predecessor(v):
    seq,rev=boundary(v)
    need(seq<MAX_NUMBER,"predecessor at SQLite upper bound")
    return seq,rev


def fact_count(v):
    need(n(v)<=MAX_FACTS,"fact count exceeds 4096")
    return v


def body(s):
    need(type(s) is str and 1<=len(s.encode("utf-8"))<=CAP,
         "bounded decoded UTF-8 body must be nonempty and no more than 1048576 bytes")
    return len(s.encode("utf-8"))


def terminal_receipt(d):
    obj(d,("owner","predecessor","current","record_sha256","body_sha256"))
    ids(d["owner"],OWNER)
    prev,before=predecessor(d["predecessor"])
    seq,after=boundary(d["current"])
    need(seq==prev+1 and after-before in (0,1),"nonconsecutive terminal boundary")
    digest(d["record_sha256"]);digest(d["body_sha256"])


def check_launch(v):
    obj(v,("binding","base_history_revision","base_seal_sha256","expected_head","mode"))
    ids(v["binding"],BINDING)
    n(v["base_history_revision"]);digest(v["base_seal_sha256"])
    need(v["mode"] in ("continue_existing","observe_existing"),"unknown trusted launch mode")
    h=v["expected_head"]
    if h.get("state")=="sealed_base":
        obj(h,("state",))
    else:
        obj(h,("state","receipt"))
        need(h["state"]=="terminal","unknown exact tip discriminant")
        terminal_receipt(h["receipt"])
        prev_seq,prev_rev=predecessor(h["receipt"]["predecessor"])
        need(0<=prev_rev-v["base_history_revision"]<=prev_seq,"selected tip cannot follow sealed base")
    return v


def check_request(v):
    obj(v,("binding","request"))
    ids(v["binding"],BINDING)
    r=v["request"]
    op=r["op"]
    shape={
        "open":("op","owner","predecessor","body"),
        "fact":("op","owner","fact_id","prior_count","body"),
        "finish":("op","owner","predecessor","fact_count","next_history_revision","body"),
        "terminal_status":("op","owner"),
    }
    need(op in shape,"unregistered Conversation operation")
    obj(r,shape[op]);ids(r["owner"],OWNER)
    if "body" in r:
        body(r["body"])
    if "predecessor" in r:
        predecessor(r["predecessor"])
    if op=="fact":
        uid(r["fact_id"]); need(n(r["prior_count"])<MAX_FACTS,"cannot append after fact budget")
    if op=="finish":
        fact_count(r["fact_count"]); want=n(r["next_history_revision"])
        need(want-r["predecessor"]["history_revision"] in (0,1),"invalid proposed history step")
    return r


def check_pair(q,a):
    r=check_request(q)
    obj(a,("binding","response"));ids(a["binding"],BINDING)
    need(q["binding"]==a["binding"],"reply came from another selected carrier binding")
    s=a["response"]
    expected={
        "open":("opened","existing"),
        "fact":("fact_stored",),
        "finish":("finished",),
        "terminal_status":("absent","unconfirmed","committed"),
    }
    kind=s["result"]
    need(kind in expected[r["op"]],"result not admissible for this exact operation")
    if kind in ("finished","committed"):
        obj(s,("result","terminal"))
        t=s["terminal"]
        obj(t,("receipt","body"))
        terminal_receipt(t["receipt"]);body(t["body"])
        need(hashlib.sha256(t["body"].encode("utf-8")).hexdigest()==t["receipt"]["body_sha256"],
             "terminal raw UTF-8 body digest mismatch")
        d=t["receipt"]
        need(d["owner"]==r["owner"],"terminal receipt echoes foreign owner")
        if kind=="finished":
            need(d["predecessor"]==r["predecessor"] and
                 d["current"]["history_revision"]==r["next_history_revision"] and
                 t["body"]==r["body"],"finish receipt did not echo original exact terminal bytes/boundary")
        return kind
    extras={"opened":("predecessor",),"existing":("predecessor",),
            "fact_stored":("fact_id","fact_count","record_sha256"),
            "absent":(),"unconfirmed":("predecessor","fact_count")}
    obj(s,("result","owner",*extras[kind]))
    ids(s["owner"],OWNER)
    need(s["owner"]==r["owner"],"reply echoes foreign owner")
    if kind in ("opened","existing","unconfirmed"):
        predecessor(s["predecessor"])
        if kind!="unconfirmed":
            need(s["predecessor"]==r["predecessor"],"open reply not bound to requested predecessor")
    if kind=="fact_stored":
        uid(s["fact_id"]);digest(s["record_sha256"])
        need(s["fact_id"]==r["fact_id"] and fact_count(s["fact_count"])==r["prior_count"]+1,"wrong fact ordinal or identity")
    if kind=="unconfirmed":
        fact_count(s["fact_count"])
    return kind


def selftest():
    need(body("a"*CAP)==body("é"*(CAP//2))==CAP,"inclusive byte edge drift")
    for x in ("", "a"*(CAP+1), "é"*(CAP//2)+"a"):
        try:
            body(x)
        except ValueError:
            continue
        raise ValueError("oversized/empty bounded body wrongly accepted")
    for q in (b'{"i":1,"i":2}',b'[]'):
        try:
            strict_json(q)
        except ValueError:
            continue
        raise ValueError("noncanonical capture envelope wrongly accepted")
    identities=[str(uuid.UUID(int=i)) for i in range(1,9)]
    binding=dict(zip(BINDING,identities[:4]))
    owner=dict(zip(OWNER,identities[4:7]))
    prev={"session_seq":2,"history_revision":4}
    curr={"session_seq":3,"history_revision":5}
    content='{"sample": "é"}'
    f={"binding":binding,"request":{"op":"finish","owner":owner,"predecessor":prev,
      "next_history_revision":curr["history_revision"],"fact_count":0,"body":content}}
    a={"binding":binding,"response":{"result":"finished","terminal":{
       "receipt":{"owner":owner,"predecessor":prev,"current":curr,
                  "record_sha256":"a"*64,"body_sha256":hashlib.sha256(content.encode()).hexdigest()},
       "body":content}}}
    need(check_pair(f,a)=="finished","known local synthetic pair rejected")
    for k in ("owner","body","binding"):
        bad=copy.deepcopy(a)
        if k=="owner":
            bad["response"]["terminal"]["receipt"]["owner"]["opened_id"]=identities[7]
        elif k=="body":
            bad["response"]["terminal"]["body"]=content+" "
        else:
            bad["binding"]["incarnation"]=identities[7]
        try:
            check_pair(f,bad)
        except ValueError:
            continue
        raise ValueError("altered expected binding/owner/body falsely accepted")
    return dict(exact_decoded_utf8_boundary=CAP,cap_and_cap_plus_one_ascii_and_utf8_pass=True,
                local_synthetic_correlation_rejects_foreign_owner_binding_and_changed_raw_body=True,
                no_transport_or_sqlite_code_executed=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    a=p.add_mutually_exclusive_group(required=True)
    a.add_argument("--selftest",action="store_true")
    a.add_argument("--request",type=Path)
    a.add_argument("--launch",type=Path)
    p.add_argument("--response",type=Path)
    o=p.parse_args()
    need(o.response is None or o.request is not None,"response requires matching request")
    if o.selftest:
        out=selftest()
    elif o.launch:
        check_launch(file_value(o.launch))
        out={"trusted_launch_payload_shape":True,"authorization_verified":False}
    else:
        q=file_value(o.request)
        check_request(q)
        out={"request_shape":True,"operation":q["request"]["op"]}
        if o.response:
            out["result"]=check_pair(q,file_value(o.response))
    out["independent_passive_oracle_only"]=True
    print(json.dumps(out,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
