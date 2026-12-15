"""Drive Files's document modes through the real worker and a local stub."""
import argparse
from collections import Counter
import hashlib
import http.server
import json
from pathlib import Path
import queue
import subprocess
import threading
import time
import urllib.parse

A,B = ("one","/fixture/a"), ("two","/fixture/b")
DOC = "заметка.md"
MISSING = "no-patch.txt"
FEATURES = [
    "widgets.controls.v1", "widgets.content.v1", "widgets.diff.v1",
    "widgets.diff.file_in_tab.v1", "surfaces.preview.v1", "documents.retarget.v1",
    "surfaces.panel.visibility.v1",
]

def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"

class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self):
        self.lock = threading.Lock()
        self.reads = []
        self.git = Counter()
        self.number = Counter()
        self.errors = []
        super().__init__(("127.0.0.1",0), Handler)

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        params = dict(urllib.parse.parse_qsl(url.query))
        session, path = params.pop("session_dir",None), params.pop("path","")
        endpoint = url.path
        status = 200
        with self.server.lock:
            if params or session not in (A[1],B[1]) or self.headers.get("Authorization") != "Bearer fixture":
                self.server.errors.append((endpoint,session,path,params))
                self.send_error(403)
                return
            if endpoint == "/workspace/changes/paths":
                self.server.git[session] += 1
                payload = {"repository":True, "entries":[
                    {"path":DOC,"status":"modified"},{"path":MISSING,"status":"modified"}]}
            elif endpoint in ("/workspace/file","/workspace/diff") and path in (DOC,MISSING):
                key = (endpoint,session,path)
                self.server.reads.append(key)
                self.server.number[key] += 1
                i = self.server.number[key]
                if endpoint == "/workspace/file" and path == DOC:
                    payload = {"text":f"# file {session}:{i}","patch":"NOT A FILE"}
                elif endpoint == "/workspace/diff" and path == DOC:
                    payload = {"patch":f"@@ diff {session}:{i}","text":"NOT A DIFF"}
                elif endpoint == "/workspace/file" and path == MISSING:
                    payload = {"kind":"binary","patch":"NOT A FILE"}
                else:
                    payload = {"kind":"unavailable","text":"NOT A DIFF"}
            else:
                self.server.errors.append((endpoint,session,path))
                status,payload = 404,{"error":"unexpected test route"}
        data = encode(payload)
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
    def do_POST(self):
        self.server.errors.append(("unexpected write", self.path))
        self.send_error(403)
    def log_message(self,*_):
        pass

def children(value):
    yield value
    for item in value.get("children",[]):
        yield from children(item)

def wanted(kind, field, value, selected=None):
    def matches(frame):
        if frame["type"]!="view":
            return False
        nodes=list(children(frame["root"]))
        if not any(n.get("type")==kind and n.get(field)==value for n in nodes):
            return False
        if selected is not None:
            tabs=[n["value"][1] for n in nodes if n.get("action")=="document-mode" and n.get("selected")]
            if tabs!=[selected]:
                return False
        return True
    return matches

class Worker:
    def __init__(self, binary, origin):
        self.child = subprocess.Popen([binary],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE)
        self.queue = queue.Queue()
        self.trace = bytearray()
        self.frames = 0
        self.thread = threading.Thread(target=self.read,daemon=True)
        self.thread.start()
        self.send("hello", protocol=1, features=FEATURES,workspace="/fixture",
                  server={"origin":origin,"token":"fixture"})
    def read(self):
        for line in self.child.stdout:
            self.queue.put((json.loads(line),line))
        self.queue.put((None,b""))
    def send(self, kind, **values):
        self.child.stdin.write(encode({"type":kind,**values}))
        self.child.stdin.flush()
    def render(self, view, scope=A, path=DOC):
        self.send("render", context=scope[0], session_dir=scope[1], surface="document",
                  view=view, argument=path)
    def mode(self, view, mode, seq, path=DOC):
        self.send("action", view=view, action="document-mode", value=[path,mode], sequence=seq)
    def keep(self, phase, view, pred, seq=None):
        stop=time.monotonic()+4
        last=[]
        while True:
            try:
                frame,line=self.queue.get(timeout=max(0,stop-time.monotonic()))
            except queue.Empty as error:
                raise AssertionError((phase,view,last)) from error
            assert frame is not None,(phase,view)
            last=(last+[frame])[-3:]
            if frame.get("view")==view and (seq is None or frame.get("sequence")==seq) and pred(frame):
                self.trace.extend(encode({"phase":phase}))
                self.trace.extend(line)
                self.frames+=1
                return frame
    def finish(self):
        self.child.stdin.close()
        try:
            self.child.wait(timeout=6)
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.child.wait()
        self.thread.join(timeout=3)
        error=self.child.stderr.read()
        assert (self.child.returncode,error)==(0,b""),error

def workflow(w, server):
    read=lambda i: wanted("content","source",f"# file {A[1]}:{i}","file")
    code=lambda i: wanted("code","text",f"# file {A[1]}:{i}","source")
    patch=lambda i: wanted("diff","patch",f"@@ diff {A[1]}:{i}","diff")

    w.render("main")
    w.keep("file-boot","main",read(1))
    w.mode("main","source",1)
    w.keep("source-local-same-bytes","main",code(1),1)
    assert len(server.reads)==1,server.reads
    w.mode("main","diff",2)
    w.keep("diff-selects-patch","main",patch(1),2)
    w.mode("main","source",3)
    w.keep("source-cache-retained","main",code(1),3)
    assert len(server.reads)==2,server.reads

    # Wait out the SDK HTTP cache, not the live tab's retained body. Opaque
    # modes that render the same format must still own different keys.
    time.sleep(1.16)
    w.mode("main","opaque/вид",4)
    w.keep("opaque-first-distinct-bucket","main",read(2),4)
    time.sleep(1.16)
    w.mode("main","",5)
    w.keep("empty-mode-is-still-a-bucket","main",read(3),5)
    w.mode("main","opaque/вид",6)
    w.keep("opaque-retains-own-old-body","main",read(2),6)
    w.mode("main","file",7)
    w.keep("file-switch-reuses-source-not-opaque","main",read(1),7)
    w.mode("main","source",8,MISSING)
    w.keep("stale-action-wrong-path-ignored","main",read(1),8)
    assert len(server.reads)==4,server.reads

    w.render("second")
    w.keep("same-session-sibling","second",read(1))
    w.send("close",view="main")
    w.render("main2")
    w.keep("close-leaves-sibling-cache-live","main2",read(1))
    w.render("foreign",B)
    w.keep("different-session-independent","foreign",
           wanted("content","source",f"# file {B[1]}:1","file"))
    w.render("otherpath",A,MISSING)
    w.keep("binary-placeholder","otherpath",wanted("text","text","Двоичный файл"))
    w.mode("otherpath","diff",10,MISSING)
    w.keep("missing-patch-does-not-use-text","otherpath",
           wanted("text","text","Сравнение недоступно"),10)
    w.render("third")
    w.keep("other-path-does-not-change-document-mode","third",read(1))
    errors=server.errors
    assert not errors,errors
    expected=[
        ("/workspace/file",A[1],DOC),("/workspace/diff",A[1],DOC),
        ("/workspace/file",A[1],DOC),("/workspace/file",A[1],DOC),
        ("/workspace/file",B[1],DOC),("/workspace/file",A[1],MISSING),
        ("/workspace/diff",A[1],MISSING),
    ]
    assert server.reads==expected, (server.reads,expected)
    assert server.git==Counter({A[1]:1,B[1]:1}),server.git

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("binary",type=lambda p:Path(p).resolve())
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    server=Server()
    t=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.025},daemon=True)
    t.start()
    worker=Worker(args.binary,f"http://127.0.0.1:{server.server_port}")
    try:
        workflow(worker,server)
    finally:
        worker.finish()
        server.shutdown()
        server.server_close()
        t.join(timeout=2)
    data=bytes(worker.trace)+encode({"document_reads":server.reads,"git_reads":dict(sorted(server.git.items()))})
    print(f"{worker.frames} stable frames; {len(server.reads)} document GET; "
          f"{sum(server.git.values())} git GET; {len(data)} bytes; sha256 {hashlib.sha256(data).hexdigest()}")
    args.output.write_bytes(data)

if __name__=="__main__":
    main()
