from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Lock, Thread
from urllib.parse import urlsplit
import hashlib
import json
import os
import select
import subprocess
import sys
import time

OLD="old.txt"
NEW="new.txt"
KEEP="common.txt"
READ="/workspace/list"
FAST="/workspace/changes/paths"
LEGACY="/workspace/changes"
CASES=["modern","legacy","error"]
class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*_):
        pass
    def reply(self,status,doc):
        body=json.dumps(doc,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        route=urlsplit(self.path).path
        with self.server.lock:
            phase=self.server.phase
            case=self.server.case
            self.server.calls.append(("GET",route,phase,time.monotonic()))
        if route==READ:
            names=[OLD if phase==0 else NEW,KEEP]
            self.reply(200,{"workspace_path":"/synthetic/project","truncated":False,
                       "entries":[{"name":n,"path":n,"kind":"file"} for n in names]})
            return
        if case=="legacy" and route==FAST:
            self.reply(404,{"error":"unknown app-server HTTP endpoint"})
            return
        if route!=(LEGACY if case=="legacy" else FAST):
            self.reply(404,{"error":"fixture unexpected path"})
            return
        if not phase:
            self.reply(200,{"repository":True,"entries":[{"path":KEEP,"status":"added"}]})
            return
        self.server.started.set()
        if not self.server.release.wait(5):
            self.reply(504,{"error":"fixture gate timed out"})
            return
        if case=="error":
            self.reply(503,{"error":"fixture Git transient error"})
        else:
            self.reply(200,{"repository":True,"entries":[{"path":KEEP,"status":"modified"},
                                                       {"path":NEW,"status":"modified"}]})
    def do_POST(self):
        with self.server.lock:
            self.server.calls.append(("POST",urlsplit(self.path).path,self.server.phase,time.monotonic()))
        self.reply(405,{"error":"read-only fixture"})
def rows_of(frame):
    if frame.get("type")!="view" or frame.get("view")!="panel":
        return {}
    node=next((n for n in frame.get("root",{}).get("children",[]) if n.get("type")=="tree"),None)
    return {r["id"]:r for r in node.get("rows",[])} if node else {}
def look(rows,id):
    # Missing explicit tint and the normal default both mean uncoloured.
    return rows.get(id,{}).get("icon_tone")
def exercise(v,case,server):
    corrected=v.endswith("after")
    server.case=case
    server.phase=0
    server.started=Event()
    server.release=Event()
    server.calls=[]
    p=subprocess.Popen(["bin/"+v+"-files"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    pending=b""
    observed=[]
    def send(msg):
        p.stdin.write((json.dumps(msg,ensure_ascii=False)+"\n").encode())
        p.stdin.flush()
    def consume(predicate,timeout):
        nonlocal pending
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            if b"\n" not in pending:
                if not select.select([p.stdout],[],[],max(0,deadline-time.monotonic()))[0]:
                    return None
                chunk=os.read(p.stdout.fileno(),65536)
                assert chunk,(v,case,p.poll())
                pending += chunk
                continue
            line,pending=pending.split(b"\n",1)
            got=json.loads(line)
            rows=rows_of(got)
            observed.append(("render",sorted(rows),look(rows,KEEP),look(rows,NEW)))
            if predicate(rows):
                return line+b"\n"
        return None
    try:
        origin=f"http://127.0.0.1:{server.server_address[1]}"
        send({"type":"hello","protocol":4,"features":[],"server":{"origin":origin,"token":"fixture-read-only"}})
        send({"type":"render","context":"fixture","view":"panel","surface":"panel","session_dir":"/synthetic/session"})
        old=consume(lambda r:OLD in r and look(r,KEEP)=="success",3)
        assert old is not None,(v,case,"initial colour",observed)
        # Let the existing SDK HTTP read cache expire. No Files production timeout
        # is modified. The event below is the sole requested refresh.
        time.sleep(1.2)
        with server.lock: server.phase=1
        send({"type":"event","context":"fixture","event":"run_settled","session_dir":"/synthetic/session"})
        assert server.started.wait(3),(v,case,"Git unavailable",server.calls)
        early=consume(lambda r:NEW in r,0.6)
        with server.lock: during=list(server.calls)
        count=lambda calls,path,phase:sum(pth==path and p==phase for _,pth,p,_ in calls)
        assert (early is not None)==corrected,(v,case,"premature/stale rows",observed,during)
        assert count(during,READ,1)==int(corrected),(v,case,during)
        if early:
            early_docs=rows_of(json.loads(early))
            assert OLD not in early_docs and look(early_docs,KEEP)=="success"
            assert look(early_docs,NEW) in (None,"default")
        server.release.set()
        final=consume(lambda r:NEW in r and OLD not in r and (
            look(r,KEEP) in (None,"default") if case=="error" else
            look(r,KEEP)=="warning" and look(r,NEW)=="warning"),3)
        assert final is not None,(v,case,"Git completion never repainted",observed,server.calls)
        with server.lock: calls=list(server.calls)
        assert count(calls,READ,0)==1 and count(calls,READ,1)==1,(v,case,calls)
        assert all(m=="GET" and route in (READ,FAST,LEGACY) for m,route,_,_ in calls)
        if case=="legacy":
            assert count(calls,FAST,0)==1 and count(calls,FAST,1)==0,(v,case,calls)
            assert count(calls,LEGACY,0)==1 and count(calls,LEGACY,1)==1
        else:
            assert count(calls,FAST,0)==1 and count(calls,FAST,1)==1
            assert all(r!=LEGACY for _,r,_,_ in calls)
        Path(v,case+"-settled.ndjson").write_bytes(old+final)
        Path(v,case+"-held.ndjson").write_bytes(early or b"")
        Path(v,case+"-trace.json").write_text(json.dumps({"during":[[a,b,c] for a,b,c,_ in during],
          "complete":[[a,b,c] for a,b,c,_ in calls],"observed":observed},ensure_ascii=False,indent=2)+"\n")
        print(v,case,"early",bool(early),"settled",hashlib.sha256(old+final).hexdigest(),flush=True)
        return old+final
    finally:
        server.release.set()
        p.stdin.close()
        p.stdin=None
        try:
            _,stderr=p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise
        assert p.returncode==0 and not stderr,(v,case,stderr)
with ThreadingHTTPServer(("127.0.0.1",0),Fixture) as server:
    server.lock=Lock()
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        variants=sys.argv[1:] or ["before","after","stack-before","stack-after"]
        results={v:{case:exercise(v,case,server) for case in CASES} for v in variants}
        for a,b in zip(variants[::2],variants[1::2]):
            assert results[a]==results[b],(a,b)
    finally:
        server.shutdown()
        thread.join()
