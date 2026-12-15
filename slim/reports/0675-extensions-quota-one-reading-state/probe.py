#!/usr/bin/env python3
"""Exercise a compiled Quota worker with gated localhost replies, no external service.
Usage: TZ=UTC python3 -B probe.py path/to/quota path/to/packages/quota/extension.json"""
import http.server, json, os, queue, subprocess, sys, tempfile, threading
from pathlib import Path

calls = []
gate = queue.Queue()
class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        assert self.path == "/model/quota?session_dir=%2Ftest"
        assert self.headers["Authorization"] == "Bearer fixture"
        calls.append(self.path)
        reply = queue.Queue()
        gate.put(reply)
        status, data = reply.get(timeout=10)
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*_): pass

def text(obj): return json.dumps(obj,ensure_ascii=False,separators=(",",":"))

def run(server, tmp, hide):
    manifest = json.loads(Path(sys.argv[2]).read_text())
    p = subprocess.Popen([str(Path(sys.argv[1]).resolve())], cwd=tmp, env=dict(os.environ, XDG_CONFIG_HOME=tmp, TZ="UTC"),
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    inbox = queue.Queue()
    def receive():
        for line in p.stdout:
            inbox.put(json.loads(line))
    threading.Thread(target=receive,daemon=True).start()
    def send(t, **fields):
        p.stdin.write(text(dict(type=t,context="demo", **fields))+"\n")
        p.stdin.flush()
    def wait(match):
        while True:
            msg=inbox.get(timeout=4)
            if match(msg):
                return msg
    def trigger(view="popup"):
        send("action",view=view,action="refresh",value=None,sequence=7)
    def render(surface, view):
        send("render",view=view,session_dir="/test",surface=surface)
        return wait(lambda m:m.get("view")==view)
    def observe(stage, label, requests, empty=False, retry=False, ring=None):
        badge = render("badge",stage+"-b")
        popup = render("popup",stage+"-p")
        assert label in text(popup) and label in text(badge), (stage,badge,popup)
        assert badge["hidden"] == (hide and empty), (stage,badge)
        assert ('"action":"refresh"' in text(popup)) == retry, (stage,popup)
        assert badge["face"].get("percent")==ring, (stage,badge)
        assert len(calls)==requests and gate.empty(), (stage,calls)
        print(text([hide,stage,badge,popup,requests]))
        send("close",view=stage+"-b")
        send("close",view=stage+"-p")
    def next_request():
        return gate.get(timeout=4)
    def publish(ticket, code, payload, label):
        ticket.put((code,payload))
        updated = wait(lambda m: m.get("view")=="popup")
        assert label in text(updated), (label,updated)
    def refresh():
        send("event",event="run_settled",session_dir="/test")
        return next_request()
    def report(used):
        return {"buckets":[{"id":"main","windows":[{"id":"weekly","used_percent":used}]},
                           {"id":"reference","informational":True,"windows":[{"id":"monthly","used_percent":100}]}]}
    try:
        send("hello",protocol=1,features=manifest["required_features"],workspace="/fixture",
             server={"origin":"http://127.0.0.1:%d"%server.server_port,"token":"fixture"})
        send("context", session_dir="/test", workspace="/fixture", window_visual={
             "revision":1, "preferences":{"hide_when_empty":hide}})
        render("badge","badge")
        render("popup","popup")
        first=next_request()
        trigger()
        observe("initial","Загрузка",1,empty=True)
        publish(first,500,{"error":"пример"},"Повторить")
        trigger("badge")
        observe("failed","Не удалось получить",1,retry=True)
        trigger()
        second=next_request()
        trigger()
        observe("retry","Загрузка",2)
        publish(second,200,report(13),"осталось 87%")
        trigger()
        observe("success","осталось 87%",2,ring=87)
        third=refresh()
        observe("stale","осталось 87%",3,ring=87)
        publish(third,200,None,"Провайдер не сообщает")
        trigger()
        observe("null","Провайдер не сообщает",3,empty=True)
        fourth=refresh()
        observe("stale-null","Провайдер не сообщает",4,empty=True)
        publish(fourth,500,{"error":"blocked"},"Повторить")
        observe("failed-again","Не удалось получить",4,retry=True)
        trigger()
        fifth=next_request()
        observe("retry-again","Загрузка",5)
        publish(fifth,200,report(71),"осталось 29%")
        observe("recovered","осталось 29%",5,ring=29)
        p.stdin.close()
        assert p.wait(timeout=4)==0 and not p.stderr.read()
        assert len(calls)==5 and gate.empty()
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()

with http.server.ThreadingHTTPServer(("127.0.0.1",0),Server) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    for hide in [False,True]:
        calls.clear()
        with tempfile.TemporaryDirectory() as tmp:
            run(server,tmp,hide)
    server.shutdown()
