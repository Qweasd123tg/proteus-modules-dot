"""Compare the real TPS worker using gated, loopback-only synthetic usage."""
import argparse
from contextlib import contextmanager
import hashlib
import http.server
import json
from pathlib import Path
import queue
import subprocess
import threading
import time
import urllib.parse

FEATURES = [
    "surfaces.preview.v1", "session.state_only.v1", "surfaces.badge.visibility.v1",
    "surfaces.page.embedded.v1", "widgets.setting_row.v1", "widgets.setting_row.reset.v1",
    "preferences.visual.v1",
]
A, B = ("a", "/fixture/a"), ("b", "/fixture/b")
PROVIDER = "fixture"
MODELS = ("model-one", "model-two")
NO = object()

def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"

def request_data(model, output):
    return {"requests": [{
        "model": {"provider": PROVIDER, "model": model},
        "origin": "direct", "status": "completed",
        "started_at_ms": 100, "finished_at_ms": 1100,
        "usage": {"output_tokens": output},
    }]}

class Gate:
    def __init__(self, route):
        self.route = route
        self.ready = threading.Event()
        self.status = 500
        self.body = {"error": "fixture gate closed"}

    def reply(self, body, status=200):
        self.body, self.status = body, status
        self.ready.set()

class Listener(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        self.inbox = queue.Queue()
        self.requests = []
        self.gates = []
        self.errors = []
        super().__init__(("127.0.0.1", 0), Handler)

    def expect(self, endpoint, scope, model=NO, *, timeout=4):
        try:
            gate = self.inbox.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError(("missing request", endpoint, scope, self.requests, self.errors))
        expected = {("source","cache"), ("session_dir",scope[1])}
        if model is not NO:
            expected.update([("provider", PROVIDER), ("model", model)])
        assert gate.route == (endpoint, sorted(expected)), (gate.route, endpoint, expected)
        return gate

    def quiet(self, wait):
        try:
            gate = self.inbox.get(timeout=wait)
        except queue.Empty:
            assert not self.errors, self.errors
            return
        raise AssertionError(("unexpected request", gate.route, self.requests))

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        if self.headers.get("Authorization") != "Bearer fixture":
            self.server.errors.append(("unexpected authorization", self.path))
            self.send_error(403)
            return
        if parsed.path not in ("/usage/latest", "/usage"):
            self.server.errors.append(("unexpected endpoint", self.path))
            self.send_error(404)
            return
        route = (parsed.path, sorted(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)))
        gate = Gate(route)
        self.server.requests.append(route)
        self.server.gates.append(gate)
        self.server.inbox.put(gate)
        gate.ready.wait(timeout=7)
        data = encode(gate.body)
        self.send_response(gate.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *_):
        pass

@contextmanager
def listener():
    h = Listener()
    thread = threading.Thread(target=h.serve_forever, kwargs={"poll_interval":.025}, daemon=True)
    thread.start()
    try:
        yield h
    finally:
        for gate in h.gates:
            gate.ready.set()
        h.shutdown()
        h.server_close()
        thread.join(timeout=3)

class Worker:
    def __init__(self, binary, server):
        self.child = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE)
        self.queue = queue.Queue()
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()
        self.selected = bytearray()
        self.count = 0
        self.send("hello", protocol=1, features=FEATURES, workspace="/fixture",
                  server={"origin":f"http://127.0.0.1:{server.server_port}", "token":"fixture"})

    def read(self):
        for line in self.child.stdout:
            self.queue.put((json.loads(line), line))
        self.queue.put((None, b""))

    def send(self, kind, scope=None, **values):
        if scope is not None:
            values = {"context":scope[0], "session_dir":scope[1], **values}
        self.child.stdin.write(encode({"type":kind, **values}))
        self.child.stdin.flush()

    def snapshot(self, scope, model, active=None, runs=0, live=None):
        config = {"model":{"provider":PROVIDER,"name":model}} if model is not None else {}
        state = {"config":config,"execution":{"active":active},"activity":{"running_runs":runs}}
        if live is not None:
            state["generation_metrics"] = {
                "model":{"provider":PROVIDER,"model":model}, "live_tps":live, "ttft_ms":412}
        self.send("session_snapshot", scope, state=state, entries=[])

    def render(self, scope, view, surface):
        self.send("render", scope, view=view, surface=surface)

    def keep(self, phase, view, pred):
        recent, stop = [], time.monotonic() + 4
        while True:
            try:
                frame, line = self.queue.get(timeout=max(0, stop - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError(("missing frame", phase, view, recent)) from error
            assert frame is not None, (phase, view, self.child.returncode)
            recent = (recent + [frame])[-5:]
            if frame.get("view") == view and pred(frame):
                self.selected.extend(encode({"mark":phase}))
                self.selected.extend(line)
                self.count += 1
                return frame

    def finish(self):
        self.child.stdin.close()
        try:
            self.child.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.child.wait()
        self.reader.join(timeout=3)
        stderr = self.child.stderr.read()
        assert (self.child.returncode, stderr) == (0, b""), stderr

def badge(label, hidden=None):
    return lambda f: (f["type"] == "badge" and f["title"] == label
                      and (hidden is None or f["hidden"] == hidden))

def popup(line, extra=None):
    def matches(frame):
        if frame["type"] != "view":
            return False
        words = [x.get("text") for x in frame["root"].get("children", [])]
        return line in words and (extra is None or extra in words)
    return matches

def static_page(frame):
    return frame["type"] == "view" and any(
        x.get("id") == "tps-precision" for x in frame["root"].get("children", []))

def workflow(w, h):
    one, _ = MODELS
    w.snapshot(A, one)
    w.render(A, "preferences", "page")
    w.keep("static-first", "preferences", static_page)
    w.render(A, "demo", "preview")
    w.keep("demo-first", "demo", lambda f: f["type"] == "view")
    w.render(A, "other", "document")
    w.keep("unsupported-document", "other", 
           lambda f: f["type"] == "view" and "Unsupported TPS surface" in str(f["root"]))
    h.quiet(.16)
    w.render(A, "active", "badge")
    h.expect("/usage/latest", A, one).reply(None)
    w.keep("badge-null", "active", badge("Загрузка TPS…", True))

    # No retry while the only live view has been changed into a static page.
    w.render(A, "active", "page")
    w.keep("rebound-static", "active", static_page)
    h.quiet(2.21)

    # An overdue read is shared with the popup; only a popup requests
    # the average, and the demonstration must never take part in it.
    w.render(A, "active", "badge")
    h.expect("/usage/latest", A, one).reply(request_data(one, 41))
    w.keep("badge-positive", "active", badge("TPS последнего запроса", False))
    h.quiet(.11)
    w.render(A, "active-popup", "popup")
    h.expect("/usage", A).reply(request_data(one, 38))
    w.keep("popup-ready", "active-popup", popup("Последний · 41 TPS", "В среднем · 38 TPS"))
    w.render(A, "active", "preview")
    w.keep("badge-rebound-preview", "active", lambda f: f["type"] == "view")

    # The remaining live popup must still sample on a run-settled event.
    w.send("event", A, event="run_settled")
    h.expect("/usage/latest", A, one).reply(request_data(one, 42))
    h.expect("/usage", A).reply(request_data(one, 39))
    w.keep("sibling-popup-survives", "active-popup", popup("Последний · 42 TPS", "В среднем · 39 TPS"))
    w.render(A, "active-popup", "page")
    w.keep("last-rebound-static", "active-popup", static_page)
    w.send("event", A, event="run_settled")
    h.quiet(2.21)

    # An unaddressed view and an addressed view without a server have
    # distinct display states, but neither owns a transport request.
    w.send("render", view="unaddressed", context="none", session_dir=None,surface="popup")
    w.keep("no-session", "unaddressed",
           popup("Последний · — TPS", "Нет активной сессии."))
    w.send("hello",protocol=1,features=FEATURES,workspace="/fixture")
    w.snapshot(B, one)
    w.render(B, "offline", "badge")
    w.keep("no-server", "offline", badge("Загрузка TPS…", True))
    h.quiet(.15)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("binary", type=lambda p: Path(p).resolve())
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    with listener() as h:
        w = Worker(args.binary, h)
        try:
            workflow(w, h)
        finally:
            for gate in h.gates:
                gate.ready.set()
            w.finish()
        assert not h.errors, h.errors
        data = bytes(w.selected) + encode({"http":h.requests})
        args.output.write_bytes(data)
        print(f"stable_frames={w.count} http_requests={len(h.requests)} "
              f"bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()}")

if __name__ == "__main__":
    main()
