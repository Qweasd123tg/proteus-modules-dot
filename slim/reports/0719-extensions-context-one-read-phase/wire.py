"""Copy and compare stable worker frames and all gated mock HTTP requests."""
from concurrent.futures import ThreadPoolExecutor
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
    count = opens = 0
    result = bytearray()
    requests = []
    def record(p, a, b=None):
        nonlocal count, opens
        result.extend(b"".join(p.frames))
        count += len(p.frames)
        opens += p.incoming
        requests.append(a.record if b is None else [a.record,b.record])

    with case(exe) as (p, server):
        p.hint(10,new=True)
        p.render()
        first=server.expect(COMPACT)
        p.loading()
        p.render("peer","peer")
        p.loading("peer")
        server.no_request()
        first.answer(reading(10))
        p.loaded(10)
        # Sibling callbacks may arrive before the primary. Explicit render is a barrier.
        p.render("peer","peer")
        p.loaded(10,"peer")
        server.no_request()
        p.hint(0,new=True,session="/b",context="separate")
        p.render("other","separate","/b")
        server.expect(("usage","/b")).answer(reading(3))
        p.loaded(3,"other")
        p.render()
        p.loaded(10)
        server.no_request()
        record(p,server)

    for status in (200,400,404):
        with case(exe) as (p, server):
            p.hint(10,new=True)
            p.render()
            p.loading()
            server.expect(COMPACT).answer({"ignored":True},status)
            full=server.expect(FULL)
            server.no_request(1.15 if status==404 else .11)
            p.render("peer")
            p.loading("peer")
            server.no_request()
            full.answer({"history":{"estimated_tokens":44}})
            p.wait("pane",lambda x:"Оценка истории чата: 44" in json.dumps(x,ensure_ascii=False))
            server.no_request()
            record(p,server)

    with case(exe) as (p, server):
        p.hint(10,new=True)
        p.render()
        p.loading()
        # Older server can already supply a full history from the compact route.
        server.expect(COMPACT).answer({"history":{"estimated_tokens":29}})
        p.wait("pane",lambda x:"Оценка истории чата: 29" in json.dumps(x,ensure_ascii=False))
        p.render()
        p.wait("pane",lambda x:"Оценка истории чата: 29" in json.dumps(x,ensure_ascii=False))
        server.no_request()
        record(p,server)

    for change_hint in (False,True):
        with case(exe) as (p,server):
            p.hint(10,new=True)
            p.render()
            p.loading()
            server.expect(COMPACT).answer({"error":"old endpoint"},404)
            server.expect(FULL).answer({"error":"local fixture failed"},503)
            start=time.monotonic()
            p.refusal("local fixture failed")
            if change_hint:
                p.hint(20)
                p.refusal("local fixture failed")
                p.send("event",context="window",event="run_settled")
                p.refusal("local fixture failed")
            server.no_request(.4)
            retry=server.expect(COMPACT if change_hint else FULL,timeout=7)
            elapsed=time.monotonic()-start
            assert 4.2 <= elapsed <= 6.9,elapsed
            retry.answer(reading(22))
            p.loaded(22)
            server.no_request()
            record(p,server)

    with case(exe) as (p,server):
        p.hint(10,new=True)
        p.render()
        p.loading()
        server.expect(COMPACT).answer({"error":"explicit refusal"},429)
        p.refusal("explicit refusal")
        server.no_request()
        p.hint(20)
        p.refusal("explicit refusal")
        p.refresh()
        server.expect(COMPACT).answer(reading(20))
        p.loaded(20)
        p.send("close",view="pane")
        p.render()
        server.expect(COMPACT).answer(reading(25))
        p.loaded(25)
        server.no_request()
        record(p,server)

    with case(exe) as (p,server), listener() as next_server:
        p.hint(10,new=True)
        p.render()
        p.loading()
        server.expect(COMPACT).answer({"error":"old server"},500)
        p.refusal("old server")
        p.hello(next_server)
        p.hint("unknown")
        next_server.expect(FULL).answer(reading(8))
        p.loaded(8)
        server.no_request()
        next_server.no_request()
        record(p,server,next_server)
    return len(requests), opens, count, requests, len(result), hashlib.sha256(result).hexdigest()


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes=list(pool.map(suite,(str(Path(x).resolve()) for x in sys.argv[1:])))
    for answer in outcomes:
        print(*answer,flush=True)
    assert len(set(repr(x) for x in outcomes)) == 1
