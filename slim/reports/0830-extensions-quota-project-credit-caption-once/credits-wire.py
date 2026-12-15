#!/usr/bin/env python3
"""Controlled read-only Quota stdio: visible credit captions and malformed diagnostics."""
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
import urllib.parse


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"


def walk(tree):
    if isinstance(tree, dict):
        yield tree
        for child in tree.values():
            yield from walk(child)
    elif isinstance(tree, list):
        for child in tree:
            yield from walk(child)


MISSING=object()
# Exact label when shown, whether an explicit zero, and whether the provider
# supplied a credits object instead of malformed unstructured metadata.
CASES=[
    (MISSING,None,False,False),
    (None,None,False,False),
    (False,"нет доступных",False,False),
    (0,"нет доступных",False,False),
    ("0","нет доступных",False,False),
    ([0],"нет доступных",False,False),
    ({},"нет доступных",False,True),
    ({"available":True},"доступны",False,True),
    ({"available":"true"},"нет доступных",False,True),
    ({"balance":None,"available":True},"доступны",False,True),
    ({"balance":""},"",False,True),
    ({"balance":0,"available":True},"0",True,True),
    ({"balance":-0.0},"-0.0",True,True),
    ({"balance":" -0.0e-999 ","available":True}," -0.0e-999 ",True,True),
    ({"balance":"0E+50"},"0E+50",True,True),
    ({"balance":"1e-999"},"1e-999",False,True),
    ({"balance":" +0.1e-999 "}," +0.1e-999 ",False,True),
    ({"balance":"0e"},"0e",False,True),
    ({"balance":" 0\tя "}," 0\tя ",False,True),
    ({"balance":'Остаток 🌊 "бонус"'},'Остаток 🌊 "бонус"',False,True),
    ({"balance":12.5},"12.5",False,True),
    ({"balance":[0,True]},"[0,true]",False,True),
    ({"balance":{"x":0,"z":"тест"}},'{"x":0,"z":"тест"}',False,True),
    ({"balance":False},"false",False,True),
    ({"balance":0,"unlimited":True},"без ограничений",False,True),
    ({"balance":" -0.0 ","unlimited":"true"}," -0.0 ",True,True),
    ({"balance":{"credits":0},"unlimited":True},"без ограничений",False,True),
]

tickets=queue.Queue()
reads=[]

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        target=urllib.parse.urlsplit(self.path)
        assert target.path=="/model/quota",self.path
        session=urllib.parse.parse_qs(target.query)["session_dir"][0]
        assert self.headers["Authorization"]=="Bearer fixture"
        reads.append(session)
        gate=queue.Queue()
        tickets.put((session,gate))
        data=encode(gate.get(timeout=4))
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        raise AssertionError("read fixture should not receive writes")

    def log_message(self,*_):
        pass


program,manifest=map(lambda p:Path(p).resolve(),sys.argv[1:])
features=json.loads(manifest.read_bytes())["required_features"]


def run(server,tmp,hide):
    worker=subprocess.Popen([program],cwd=tmp,
        env=dict(os.environ,XDG_CONFIG_HOME=tmp,TZ="UTC"),
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    inbox=queue.Queue()
    writes=[]
    def receive():
        for raw in worker.stdout:
            frame=json.loads(raw)
            if frame.get("type") in ("set_visual_preferences","set_session"):
                writes.append(frame)
            inbox.put((frame,raw))
        inbox.put((None,b""))
    thread=threading.Thread(target=receive,daemon=True)
    thread.start()
    def send(kind,**args):
        worker.stdin.write(encode(dict(type=kind,context="fixture",**args)))
        worker.stdin.flush()
    def wait(predicate):
        while True:
            message,raw=inbox.get(timeout=4)
            assert message is not None,worker.stderr.read()
            if predicate(message):
                return message,raw
    try:
        send("hello",protocol=1,features=features,
             server={"origin":f"http://127.0.0.1:{server.server_port}","token":"fixture"})
        output=[]
        for n,(value,caption,zero,object_) in enumerate(CASES):
            session=f"/credit-fixture/{int(hide)}/{n}"
            badge_id,popup_id=f"badge-{n}",f"popup-{n}"
            marker=f"Снимок-{int(hide)}-{n}"
            hides_empty=n%2==0
            # Some captions also accompany unrelated measured limits. That
            # limit, not malformed credits, must keep the badge visible.
            known_limit=n in (4,14)
            snapshot={"plan":marker,"buckets":[{"id":"synthetic","windows":[{"id":"weekly","used_percent":50}]}] if known_limit else []}
            if value is not MISSING:
                snapshot["credits"]=value
            send("context",session_dir=session,workspace="/synthetic",
                 window_visual={"revision":n+1,"preferences":{
                     "hide_zero_credits":hide,"hide_when_empty":hides_empty}})
            send("render",view=badge_id,surface="badge",session_dir=session)
            send("render",view=popup_id,surface="popup",session_dir=session)
            called,gate=tickets.get(timeout=4)
            assert called==session,(called,session)
            gate.put(snapshot)

            tip,b=wait(lambda m:m.get("view")==badge_id and f"План: {marker}" in m.get("lines",[]))
            card,c=wait(lambda m:m.get("view")==popup_id and any(
                node.get("text") == f"· {marker}" for node in walk(m.get("root"))))
            shown=caption is not None and not (zero and hide)
            visible=known_limit or shown and object_
            assert tip["hidden"]==(hides_empty and not visible),(n,tip)
            assert tip["title"]==("Лимиты: осталось 50%" if known_limit else "Лимиты модели"),tip
            lines=[line for line in tip["lines"] if line.startswith("Кредиты: ")]
            assert lines==([f"Кредиты: {caption}"] if shown else []),(n,hide,lines,caption)
            captions=[node["text"] for node in walk(card["root"])
                      if isinstance(node.get("text"),str) and node["text"].startswith("Кредиты · ")]
            assert captions==([f"Кредиты · {caption}"] if shown and object_ else []),(n,hide,captions,caption)
            output.extend([b,c])
            send("close",view=badge_id,session_dir=session)
            send("close",view=popup_id,session_dir=session)
        worker.stdin.close()
        assert worker.wait(timeout=5)==0 and not worker.stderr.read()
        thread.join(5)
        assert not writes,writes
        return b"".join(output)
    finally:
        if worker.poll() is None:
            worker.kill()
            worker.wait()


with http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
    service=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":0.05},daemon=True)
    service.start()
    output=b""
    for hide in (False,True):
        with tempfile.TemporaryDirectory(prefix="quota-credits-") as tmp:
            output+=run(server,tmp,hide)
    server.shutdown()
    service.join()
assert tickets.empty(),reads
assert reads==[f"/credit-fixture/{hide}/{n}" for hide in (0,1) for n in range(len(CASES))],reads
print(json.dumps({"cases":2*len(CASES),"frames":len(output.splitlines()),"gets":len(reads),
                  "bytes":len(output),"sha256":hashlib.sha256(output).hexdigest()},sort_keys=True))
