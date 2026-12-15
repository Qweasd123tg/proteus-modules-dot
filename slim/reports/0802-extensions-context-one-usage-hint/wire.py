"""Copy and compare stable worker frames and all gated mock HTTP requests."""
from contextlib import contextmanager
import hashlib
import http.server
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import urllib.parse

FULL = ("", "/a")
COMPACT = ("usage", "/a")


class Gate:
    def __init__(self, route):
        self.route = route
        self.ready = threading.Event()
        self.status = 500
        self.body = {"error":"fixture was closed"}
    def answer(self, body, status=200):
        self.status, self.body = status, body
        self.ready.set()


class Listener(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self):
        self.requests = queue.Queue()
        self.record = []
        self.pending = []
        super().__init__(("127.0.0.1", 0), Handler)
    def expect(self, route, timeout=4):
        try:
            entry = self.requests.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError(("missing request",route,self.record))
        assert entry.route == route,(entry.route,route,self.record)
        return entry
    def no_request(self, wait=.13):
        try:
            unexpected = self.requests.get(timeout=wait)
        except queue.Empty:
            return
        raise AssertionError(("unexpected request",unexpected.route,self.record))
    def close_gates(self):
        for gate in self.pending:
            gate.ready.set()


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        request = urllib.parse.urlsplit(self.path)
        assert request.path == "/context",request
        q = urllib.parse.parse_qs(request.query)
        assert set(q) <= {"view","session_dir"},q
        assert "session_dir" in q,q
        gate = Gate((q.get("view",[""])[0],q["session_dir"][0]))
        self.server.pending.append(gate)
        self.server.record.append(gate.route)
        self.server.requests.put(gate)
        gate.ready.wait(timeout=9)
        data = json.dumps(gate.body).encode()
        self.send_response(gate.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
    def log_message(self,*_):
        pass


@contextmanager
def listener():
    h = Listener()
    t = threading.Thread(target=h.serve_forever,kwargs={"poll_interval":.025},daemon=True)
    t.start()
    try:
        yield h
    finally:
        h.close_gates()
        h.shutdown()
        h.server_close()
        t.join(timeout=1)


class Worker:
    def __init__(self, exe, server):
        self.process = subprocess.Popen([exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE)
        self.queue = queue.Queue()
        self.frames = []
        self.incoming = 0
        def read():
            for raw in self.process.stdout:
                self.queue.put((json.loads(raw),raw))
            self.queue.put((None,b""))
        self.thread = threading.Thread(target=read, daemon=True)
        self.thread.start()
        self.hello(server)
    def send(self, kind, **fields):
        raw = (json.dumps({"type":kind,**fields},ensure_ascii=False)+"\n").encode()
        self.process.stdin.write(raw)
        self.process.stdin.flush()
        self.incoming += 1
    def hello(self, server):
        self.send("hello", protocol=1, workspace="/fixture",
                  features=["widgets.cells.legend.v1"],
                  server={"origin":f"http://127.0.0.1:{server.server_port}", "token":"fixture"})
    def wait(self, view, predicate, limit=4):
        deadline = time.monotonic() + limit
        while True:
            present = deadline - time.monotonic()
            try:
                frame, raw = self.queue.get(timeout=max(0,present))
            except queue.Empty:
                raise AssertionError(("missing worker frame", view, self.frames[-2:]))
            assert frame is not None, self.process.stderr.read()
            if frame.get("view") == view and predicate(frame):
                self.frames.append(raw)
                return frame
    def hint(self, used, *, session="/a", context="window", new=False):
        hints = {"context":{"used":used, "max":100, "trigger":90}}
        if new:
            self.send("session_snapshot", context=context, session_dir=session, state=hints, entries=[])
        else:
            self.send("session_update", context=context, session_dir=session,
                      update={"type":"state","state":hints})
    def render(self, view="pane", context="window", session="/a", surface="popup"):
        self.send("render", context=context, view=view, session_dir=session, surface=surface)
    def loaded(self, value, view="pane"):
        return self.wait(view,lambda x:f"Занято {value} /" in json.dumps(x,ensure_ascii=False))
    def loading(self, view="pane"):
        return self.wait(view,lambda x:x["root"].get("type")=="loading")
    def refusal(self,label,view="pane"):
        return self.wait(view,lambda x:label in json.dumps(x,ensure_ascii=False)
                              and "Повторить" in json.dumps(x,ensure_ascii=False))
    def refresh(self, view="pane"):
        self.send("action", view=view, action="refresh")
    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=2)
        self.thread.join(timeout=1)
        err = self.process.stderr.read()
        self.process.stdout.close()
        self.process.stderr.close()
        assert self.process.returncode==0 and not err, err


@contextmanager
def case(exe):
    with listener() as server:
        p = Worker(exe,server)
        try:
            yield p, server
        finally:
            server.close_gates()
            p.close()


def reading(used):
    return {"latest_usage":{"actual":{"input_tokens":used},"max_input_tokens":100}}


def suite(exe):
    matrix = [{"context":{"used":used,"max":maximum,"trigger":90}}
              for used in [0,-0.0,12.25,-.001,1000,1e300,-1e300,None,"0",False,[],{}]
              for maximum in [None,0,100]]
    matrix.extend([{"context":None},{},{"context":"unknown"},{"context":{"max":100}}])
    snapshots = 0
    with case(exe) as (p, server):
        for i, state in enumerate(matrix):
            scope=f"owner-{i}"
            session=f"/session-{i}"
            bv=f"badge-{i}"
            pv=f"popup-{i}"
            context=state.get("context")
            hint=context if isinstance(context,dict) else {}
            used=hint.get("used")
            valid=type(used) in (int,float) and used>=0
            ring=valid and hint.get("max")==100
            p.send("session_snapshot",context=scope,session_dir=session,state=state,entries=[])
            p.render(bv,scope,session,"badge")
            badge=p.wait(bv,lambda f:f["type"]=="badge")
            assert badge["title"].startswith("Context: ")==ring,badge
            assert not server.requests.qsize(),server.record
            if ring:
                assert badge["face"]["percent"]==min(used,100),badge
            p.render(pv,scope,session)
            server.expect(("usage" if valid else "",session)).answer(reading(7))
            body=p.loaded(7,pv)
            assert body["session_dir"]==session,body
            p.send("close",view=pv)
            p.send("close",view=bv)
            p.send("close_context",context=scope)
            snapshots += 1
        server.no_request(.05)
        bundle=b"".join(p.frames)+json.dumps(server.record,separators=(",",":")).encode()
        return snapshots,p.incoming,len(p.frames),len(server.record),len(bundle),hashlib.sha256(bundle).hexdigest()

if __name__ == "__main__":
    print(*suite(str(Path(sys.argv[1]).resolve())))
