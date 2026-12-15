"""Force Files's intermediate loading frames and a stale-read ordering."""
import argparse
import hashlib
from pathlib import Path
import queue
import threading
import time
import urllib.parse

from wire import A, DOC, Handler, Server, Worker, children, encode, wanted

class Gate:
    def __init__(self):
        self.started=threading.Event()
        self.ready=threading.Event()
        self.sent=threading.Event()

class Delayed(Handler):
    def do_GET(self):
        route=urllib.parse.urlsplit(self.path).path
        gate=self.server.gates.get(route)
        if gate is not None:
            gate.started.set()
            gate.ready.wait(timeout=6)
        super().do_GET()
        if gate is not None:
            gate.sent.set()

def has_loading(frame, *, toolbar):
    return (frame["type"]=="view"
            and any(n.get("text")=="Загрузка…" for n in children(frame["root"]))
            and any(n.get("action")=="document-mode" for n in children(frame["root"]))==toolbar)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("binary",type=lambda p:Path(p).resolve())
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    server=Server()
    server.RequestHandlerClass=Delayed
    server.gates={name:Gate() for name in (
        "/workspace/changes/paths","/workspace/file","/workspace/diff")}
    g,f,d=server.gates.values()
    thread=threading.Thread(target=server.serve_forever,
                            kwargs={"poll_interval":.025},daemon=True)
    thread.start()
    w=Worker(args.binary,f"http://127.0.0.1:{server.server_port}")
    try:
        w.render("doc")
        assert g.started.wait(3) and f.started.wait(3)
        w.keep("file-pending-before-git","doc",lambda o:has_loading(o,toolbar=False))
        w.mode("doc","source",1)
        w.keep("same-read-source-pending","doc",lambda o:has_loading(o,toolbar=False),1)
        g.ready.set()
        w.keep("git-toolbar-while-file-pending","doc",lambda o:has_loading(o,toolbar=True),1)
        w.mode("doc","diff",2)
        assert d.started.wait(3)
        w.keep("diff-with-both-content-reads-pending","doc",lambda o:has_loading(o,toolbar=True),2)
        d.ready.set()
        patch=f"@@ diff {A[1]}:1"
        w.keep("diff-beats-stale-file","doc",wanted("diff","patch",patch,"diff"),2)
        f.ready.set()
        assert f.sent.wait(3)
        stop=time.monotonic()+.23
        while True:
            try:
                message,_=w.queue.get(timeout=max(0,stop-time.monotonic()))
            except queue.Empty:
                break
            assert message is not None
            if message.get("view")=="doc" and message["type"]=="view":
                assert not any(n.get("source")==f"# file {A[1]}:1" or
                               n.get("text")==f"# file {A[1]}:1" for n in children(message["root"]))
        w.render("doc")
        w.keep("current-diff-after-late-file","doc",wanted("diff","patch",patch,"diff"),2)
        assert server.reads==[("/workspace/diff",A[1],DOC),("/workspace/file",A[1],DOC)]
        assert sum(server.git.values())==1 and not server.errors
    finally:
        for gate in server.gates.values():
            gate.ready.set()
        w.finish()
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    data=bytes(w.trace)+encode({"doc_reads":server.reads,"git_reads":dict(server.git)})
    args.output.write_bytes(data)
    print(f"{w.frames} stable frames, 3 GET, {len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()}")

if __name__=="__main__":
    main()
