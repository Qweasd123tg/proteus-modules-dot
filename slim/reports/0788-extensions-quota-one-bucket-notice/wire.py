#!/usr/bin/env python3
"""Read-only Quota worker: bucket notices over gated, local HTTP."""
import hashlib,http.server,itertools,json,os,queue,subprocess,sys,tempfile,threading,time
from pathlib import Path

def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()+b"\n"
def walk(node):
    if isinstance(node,dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node,list):
        for value in node:
            yield from walk(value)

ticket=queue.Queue()
calls=[]
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        assert self.path=="/model/quota?session_dir=%2Ftest",self.path
        assert self.headers["Authorization"]=="Bearer fixture"
        calls.append(self.path)
        slot=queue.Queue();ticket.put(slot)
        payload=encode(slot.get(timeout=4))
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def log_message(self,*_):
        pass

CASES=list(itertools.product((None,False,True),(None,False,True),(False,True)))
def snapshot(with_windows):
    buckets=[{"id":f"fixture-{i}","informational":informational,
              "windows":[{"id":"weekly","used_percent":25}]} for i,(_,_,informational) in enumerate(CASES)]
    for i,(allowed,reached,_) in enumerate(CASES):
        if allowed is not None: buckets[i]["allowed"]=allowed
        if reached is not None: buckets[i]["limit_reached"]=reached
        if not with_windows: buckets[i]["windows"]=[]
    return {"buckets":buckets,"notices":["Общий флаг стенда"]}

manifest=json.loads(Path(sys.argv[2]).read_bytes())
def run(server,tmp,with_windows):
    p=subprocess.Popen([str(Path(sys.argv[1]).resolve())],cwd=tmp,
        env=dict(os.environ,XDG_CONFIG_HOME=tmp,TZ="UTC"),
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    inbox=queue.Queue()
    def receive():
        for raw in p.stdout:
            inbox.put((json.loads(raw),raw))
        inbox.put((None,b""))
    reader=threading.Thread(target=receive,daemon=True);reader.start()
    def send(kind,**args):
        p.stdin.write(encode(dict(type=kind,context="fixture",**args)));p.stdin.flush()
    def wait(check):
        stop=time.monotonic()+4
        while time.monotonic()<stop:
            msg,raw=inbox.get(timeout=max(.01,stop-time.monotonic()))
            assert msg is not None,p.stderr.read()
            if check(msg): return msg,raw
        raise AssertionError("expected frame did not arrive")
    try:
        send("hello",protocol=1,features=manifest["required_features"],
             workspace="/fixture",server={"origin":f"http://127.0.0.1:{server.server_port}","token":"fixture"})
        send("context",session_dir="/test",workspace="/fixture",
             window_visual={"revision":1,"preferences":{}})
        send("render",view="badge",surface="badge",session_dir="/test")
        send("render",view="popup",surface="popup",session_dir="/test")
        tick=ticket.get(timeout=4)
        tick.put(snapshot(with_windows))
        badge,b=wait(lambda m:m.get("view")=="badge" and "Общий флаг стенда" in m.get("lines",[]))
        popup,pop=wait(lambda m:m.get("view")=="popup" and any(
                       n.get("text")=="Общий флаг стенда" for n in walk(m.get("root"))))
        blocks=[node["children"] for node in walk(popup["root"]) if node.get("type")=="stack" and node.get("direction")!="row"
                and any(isinstance(child.get("text"),str) and child["text"].startswith("fixture-")
                        for child in walk(node) if child is not node)]
        for i,(allowed,reached,informational) in enumerate(CASES):
            name=f"fixture-{i}"
            detail,tone=(("Лимит исчерпан","danger") if reached is True else
                         ("Использование недоступно","warning") if allowed is False else (None,None))
            path=[children for children in blocks if any(n.get("text")==name for n in walk(children))][-1]
            if detail is None:
                assert not any(n.get("text") in {"Лимит исчерпан","Использование недоступно"} for n in walk(path)),path
                assert any(n.get("text")=="Провайдер не сообщил окна лимита" for n in walk(path))== (not with_windows),path
            else:
                assert (name+": "+detail.lower()) in badge["lines"],badge
                assert any(n.get("text")==detail and n.get("tone")==tone for n in walk(path)),path
                assert not any(n.get("text")=="Провайдер не сообщил окна лимита" for n in walk(path)),path
            assert any(n.get("text","").startswith("Справочный лимит") for n in walk(path))==informational,path
        assert ticket.empty()
        p.stdin.close();assert p.wait(timeout=4)==0 and not p.stderr.read()
        reader.join(4)
        return b+pop
    finally:
        if p.poll() is None: p.kill();p.wait()

with http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    root=b""
    for with_windows in (False,True):
        with tempfile.TemporaryDirectory(prefix="quota-notice-") as tmp:
            root+=run(server,tmp,with_windows)
    server.shutdown()
assert calls==["/model/quota?session_dir=%2Ftest"]*2,calls
print(len(root),hashlib.sha256(root).hexdigest(),len(calls))
