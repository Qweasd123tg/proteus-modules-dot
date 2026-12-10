from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import product
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
import copy
import hashlib
import json
import os
import select
import subprocess
import sys
import time

META={"id":"main","name":"Фикстура","windows":[]}
WINDOW={"id":"rolling","used_percent":25,"duration_seconds":18000}
# Patch may hide these cases depending on settings, but data stays reachable
# in the popup. Tuple: payload additions, expected evidence (before/after).
CASES={
  "metadata": ({"buckets":[META]},True,False),
  "metadata-windows-no-percent": ({"buckets":[dict(META,windows=[{"id":"week","resets_at":1900000000}])]},True,False),
  "metadata-mistyped-flags": ({"buckets":[dict(META,allowed="true",limit_reached=1)]},True,False),
  "empty": ({},False,False),
  "known-count": ({"buckets":[dict(META,windows=[WINDOW])]},True,True),
  "known-zero-remaining": ({"buckets":[dict(META,windows=[dict(WINDOW,used_percent=100)])]},True,True),
  "known-tiny-remaining": ({"buckets":[dict(META,windows=[dict(WINDOW,used_percent=99.96)])]},True,True),
  "known-allowed": ({"buckets":[dict(META,allowed=True)]},True,True),
  "known-not-reached": ({"buckets":[dict(META,limit_reached=False)]},True,True),
  "known-denied": ({"buckets":[dict(META,allowed=False)]},True,True),
  "known-exhausted": ({"buckets":[dict(META,allowed=False,limit_reached=True)]},True,True),
  "informational": ({"buckets":[dict(META,informational=True)]},True,True),
  "informational-and-count": ({"buckets":[dict(META,informational=True,windows=[WINDOW])]},True,True),
  "notice": ({"notices":["Синтетическая подсказка"]},True,True),
  "mixed-notices": ({"notices":[{"ignored":True},"Синтетическая подсказка"]},True,True),
  "invalid-notices": ({"notices":[{"ignored":True}]},True,False),
  "credit-positive": ({"credits":{"available":True,"balance":"8.0"}},True,True),
  "credit-nonzero-tiny": ({"credits":{"available":False,"balance":"1e-9999"}},True,True),
  "credit-unlimited": ({"credits":{"unlimited":True,"balance":"0"}},True,True),
  "credit-zero": ({"credits":{"available":False,"unlimited":False,"balance":"0"}},None,None),
  "credit-zero-with-metadata": ({"buckets":[META],"credits":{"available":False,"unlimited":False,"balance":"0"}},True,None),
  "credit-unknown": ({"credits":{"available":True}},True,True),
}
ALERTS={
  "known-denied":"Использование недоступно",
  "known-exhausted":"Лимит исчерпан",
}
class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_GET(self):
        path=urlsplit(self.path).path
        self.server.calls.append(("GET",path))
        if path!="/model/quota":
            self.send_error(404)
            return
        payload=json.dumps(self.server.snapshot,ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def do_POST(self):
        self.server.calls.append(("POST",urlsplit(self.path).path))
        self.send_error(405)
def exercise(variant,case,hide,hide_zero,server):
    addition,old_evidence,new_evidence=CASES[case]
    plan="Синтетический "+case
    snapshot=dict(copy.deepcopy(addition),plan=plan,observed_at=1700000000)
    server.snapshot=snapshot
    server.calls=[]
    origin=f"http://127.0.0.1:{server.server_address[1]}"
    commands=[
      {"type":"hello","protocol":4,"features":["preferences.visual.v1"],"server":{"origin":origin,"token":"fixture-only"}},
      {"type":"context","context":"fixture","workspace":"/synthetic","session_dir":"/synthetic/session",
       "window_visual":{"revision":1,"preferences":{"hide_when_empty":hide,"hide_zero_credits":hide_zero}}},
      {"type":"render","context":"fixture","view":"badge","surface":"badge","session_dir":"/synthetic/session"},
    ]
    p=subprocess.Popen(["bin/"+variant+"-quota"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                       env=dict(os.environ,TZ="UTC"))
    pending=b""
    def send(msg):
        p.stdin.write((json.dumps(msg,ensure_ascii=False)+"\n").encode())
        p.stdin.flush()
    def wait(pred):
        nonlocal pending
        until=time.monotonic()+6
        while True:
            if b"\n" not in pending:
                assert select.select([p.stdout],[],[],max(0,until-time.monotonic()))[0],(case,variant,hide,hide_zero,server.calls)
                chunk=os.read(p.stdout.fileno(),65536)
                assert chunk,(case,variant,hide,hide_zero,server.calls,p.poll())
                pending+=chunk
                continue
            line,pending=pending.split(b"\n",1)
            got=json.loads(line)
            if pred(got):
                return line+b"\n",got
    try:
        for cmd in commands: send(cmd)
        badge_line,badge=wait(lambda o:o.get("type")=="badge" and o.get("view")=="badge" and "План: "+plan in o.get("lines",[]))
        send({"type":"render","context":"fixture","view":"popup","surface":"popup","session_dir":"/synthetic/session"})
        popup_line,popup=wait(lambda o:o.get("type")=="view" and o.get("view")=="popup")
    finally:
        p.stdin.close()
        p.stdin=None
        try:
            _,error=p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise
        assert p.returncode==0 and not error,(case,variant,error)
    assert server.calls==[("GET","/model/quota")],(case,variant,server.calls)
    assert ("Тариф "+plan).encode() in popup_line,(case,popup)
    if case in ALERTS:
        assert badge["title"]==ALERTS[case] and not badge["hidden"],(case,badge)
    if case=="known-zero-remaining":
        assert badge["face"]["percent"]==0
    if case=="known-tiny-remaining":
        assert "осталось <0,1%" in badge["title"]
    observed_evidence=new_evidence if variant.endswith("after") else old_evidence
    if observed_evidence is None:
        observed_evidence=not hide_zero
    assert badge["hidden"] is (hide and not observed_evidence),(case,variant,hide,hide_zero,badge)
    return badge_line,popup_line,badge
def compare(baseline,candidate):
    changed=0
    for params in baseline:
        before_b,before_p,before_doc=baseline[params]
        after_b,after_p,after_doc=candidate[params]
        assert before_p==after_p,params
        if before_doc["hidden"]!=after_doc["hidden"]:
            assert before_doc["hidden"] is False and after_doc["hidden"] is True,params
            assert before_b.replace(b'"hidden":false',b'"hidden":true',1)==after_b,params
            changed+=1
        else:
            assert before_b==after_b,params
    return changed
with ThreadingHTTPServer(("127.0.0.1",0),Fixture) as server:
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        chosen=sys.argv[1:] or ["before","after","stack-before","stack-after"]
        all_results={}
        for v in chosen:
            results={params:exercise(v,*params,server) for params in product(CASES,[False,True],[False,True])}
            all_results[v]=results
            wire=b"".join(badge+popup for badge,popup,_ in results.values())
            Path(v,"native-wire.ndjson").write_bytes(wire)
            print(v,len(results),hashlib.sha256(wire).hexdigest(),flush=True)
        for a,b in zip(chosen[::2],chosen[1::2]):
            print("CHANGED_HIDE_ONLY",a,b,compare(all_results[a],all_results[b]),flush=True)
    finally:
        server.shutdown()
        thread.join()
