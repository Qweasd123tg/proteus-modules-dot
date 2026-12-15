#!/usr/bin/env python3
"""Exercise Quota ready badges and popups through real stdio and a gated HTTP fake."""
import hashlib
import http.server
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading

binary, manifest = map(lambda path: Path(path).resolve(),sys.argv[1:])
def encode(data):
    return json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()+b"\n"

requests=[]
pending=queue.Queue()
class Api(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        assert self.path=="/model/quota?session_dir=%2Fcase",self.path
        assert self.headers.get("Authorization")=="Bearer fixture"
        requests.append(self.path)
        gate=queue.Queue()
        pending.put(gate)
        payload=encode(gate.get(timeout=4))
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def log_message(self,*_):
        pass

def walk(node):
    if isinstance(node,dict):
        yield node
        for part in node.values():
            yield from walk(part)
    elif isinstance(node,list):
        for part in node:
            yield from walk(part)

def bucket(id, allowed=None, reached=None, *, info=False, used=None):
    result=dict(id=id,informational=info,windows=[])
    if allowed is not None:
        result["allowed"]=allowed
    if reached is not None:
        result["limit_reached"]=reached
    if used is not None:
        result["windows"].append({"id":"weekly","used_percent":used})
    return result

bad=bucket("unavailable",False)
full=bucket("exhausted",False,True)
info_full=bucket("informative",False,True,info=True,used=100)
malformed=bucket("malformed","false",1)
reserved=bucket("window",True,False,used=25)
cases=[
    ([],None,True),
    ([bucket("empty")],None,True),
    ([malformed],None,True),
    ([bucket("affirmed",True)],None,False),
    ([bucket("explicitly open",None,False)],None,False),
    ([bad],"warning",False),
    ([full],"danger",False),
    ([bad,full],"danger",False),
    ([full,bad],"danger",False),
    ([info_full],None,False),
    ([info_full,bad],"warning",False),
    ([info_full,reserved],"ring",False),
    ([reserved],"ring",False),
    ([malformed,bad,reserved],"warning",False),
]

def exercise(server,tmp,index,case):
    rows,priority,hidden=case
    marker=f"источник {index}"
    p=subprocess.Popen([binary],cwd=tmp,env=dict(os.environ,XDG_CONFIG_HOME=tmp,TZ="UTC"),
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    data=queue.Queue()
    def read():
        for raw in p.stdout:
            data.put((json.loads(raw),raw))
        data.put((None,b""))
    thread=threading.Thread(target=read,daemon=True)
    thread.start()
    def send(kind,**payload):
        p.stdin.write(encode(dict(type=kind,context="fixture",**payload)));p.stdin.flush()
    try:
        send("hello",protocol=1,features=json.loads(manifest.read_text())["required_features"],
             workspace="/fixture",server={"origin":f"http://127.0.0.1:{server.server_port}","token":"fixture"})
        send("context",session_dir="/case",workspace="/fixture",
             window_visual={"revision":1,"preferences":{"hide_when_empty":True}})
        for view in ("badge","popup"):
            send("render",view=view,surface=view,session_dir="/case")
        pending.get(timeout=4).put({"plan":marker,"buckets":rows})
        ready={}
        while len(ready)<2:
            item,raw=data.get(timeout=4)
            assert item is not None
            view=item.get("view")
            if view=="badge" and f"План: {marker}" in item.get("lines",[]):
                ready.setdefault(view,(item,raw))
            if view=="popup" and any(marker in n.get("text","") for n in walk(item.get("root"))):
                ready.setdefault(view,(item,raw))
        badge,b=ready["badge"]
        popup,v=ready["popup"]
        titles={"warning":"Использование недоступно","danger":"Лимит исчерпан",
                "ring":"Лимиты: осталось 75%",None:"Лимиты модели"}
        assert (badge["title"],badge["hidden"])==(titles[priority],hidden),badge
        if priority in ("warning","danger"):
            assert badge["face"]=={"type":"icon","tone":priority},badge
        elif priority=="ring":
            assert (badge["face"]["type"],badge["face"]["percent"])==("ring",75),badge
        else:
            assert badge["face"]=={"type":"icon","tone":"muted"},badge
        supposed=[]
        for row in rows:
            if row.get("limit_reached") is True:
                supposed.append((row["id"],"Лимит исчерпан","danger"))
            elif row.get("allowed") is False:
                supposed.append((row["id"],"Использование недоступно","warning"))
        actual=[(n["text"],n["tone"]) for n in walk(popup["root"])
                if n.get("text") in {"Лимит исчерпан","Использование недоступно"}]
        assert actual==[(detail,tone) for _,detail,tone in supposed],(index,popup)
        assert [s for s in badge["lines"] if any(s.endswith(": "+detail.lower()) for _,detail,_ in supposed)]==[
            f"{id}: {detail.lower()}" for id,detail,_ in supposed],(index,badge)
        assert not any(n.get("action")=="refresh" for n in walk(popup["root"])),popup
        p.stdin.close()
        assert p.wait(timeout=4)==0 and not p.stderr.read()
        thread.join(4)
        return b+v
    finally:
        if p.poll() is None:
            p.kill();p.wait()

with http.server.ThreadingHTTPServer(("127.0.0.1",0),Api) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    output=[]
    for index,case in enumerate(cases):
        with tempfile.TemporaryDirectory(prefix="quota-typed-") as tmp:
            output.append(exercise(server,tmp,index,case))
    server.shutdown()
assert len(requests)==len(cases) and pending.empty(),requests
raw=b"".join(output)
print(len(cases),len(cases)*2,len(requests),len(raw),hashlib.sha256(raw).hexdigest())
