#!/usr/bin/env python3
"""Run a real Usage binary with controlled local GETs and print named observations.
Usage: python3 -B probe.py /path/to/usage /path/to/packages/usage/extension.json
"""
import http.server, json, os, queue, subprocess, sys, tempfile, threading, time
from pathlib import Path

def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",",":"))

tickets = queue.Queue()
requests = []

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        assert self.path == "/usage?source=cache&session_dir=%2Ftest", self.path
        assert self.headers["Authorization"] == "Bearer fixture"
        requests.append(self.path)
        ticket = queue.Queue()
        tickets.put((ticket, time.monotonic()))
        status, payload, done = ticket.get(timeout=12)
        data = dump(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        done.set()

    def log_message(self, *args):
        pass

def run(server, tmp):
    config = json.loads(Path(sys.argv[2]).read_text())
    child = subprocess.Popen([str(Path(sys.argv[1]).resolve())], cwd=tmp,
        env=dict(os.environ, XDG_CONFIG_HOME=tmp, TZ="UTC"),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    inbox = queue.Queue()
    def incoming():
        for line in child.stdout:
            inbox.put(json.loads(line))
    threading.Thread(target=incoming,daemon=True).start()

    def send(kind, **fields):
        child.stdin.write(dump(dict(type=kind, context="window", **fields))+"\n")
        child.stdin.flush()

    def wait(view, needle=""):
        deadline = time.monotonic()+4
        while time.monotonic()<deadline:
            try:
                message = inbox.get(timeout=.1)
            except queue.Empty:
                continue
            if message.get("view")==view and needle in dump(message):
                return message
        raise AssertionError(("missing frame",view,needle))

    def render(surface, view):
        send("render", view=view, surface=surface, session_dir="/test")
        return wait(view)

    def settle(name="run_settled"):
        send("event", event=name, session_dir="/test")

    def no_more(duration):
        try:
            tickets.get(timeout=duration)
        except queue.Empty:
            return
        raise AssertionError(("unexpected GET",requests))

    def read(timeout=3):
        try:
            return tickets.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError(("missing GET",requests)) from None

    def answer(ticket, payload, status=200):
        ready = threading.Event()
        start = time.monotonic()
        ticket.put((status, payload, ready))
        assert ready.wait(timeout=3)
        return start

    def ledger(count):
        return {"requests":[{"model":{"model":"gpt-6-astra"},"usage":{
            "input_tokens":count, "output_tokens":5,"cached_input_tokens":count//2}}]}

    def observe(stage, count, expected):
        face = render("badge",stage+"b")
        popup = render("popup",stage+"p")
        assert ("Вход "+(str(count) if count else "—")) in dump(popup), (stage,popup)
        label = "Объём" if count is None else f"Cache hit 50% · Вх {count} · Вых 5"
        assert face["face"]["text"] == label, (stage,face)
        assert len(requests)==expected and tickets.empty(), (stage,requests)
        print(dump([stage,face,popup,expected]),flush=True)
        send("close",view=stage+"b")
        send("close",view=stage+"p")

    try:
        send("hello",protocol=1,features=config["required_features"],workspace="/fixture",
             server={"origin":f"http://127.0.0.1:{server.server_port}","token":"fixture"})
        send("context",session_dir="/test",workspace="/fixture",window_visual={
             "revision":1,"preferences":{"badge_display":"all"}})
        render("page","settings")
        render("preview","sample")
        no_more(.07)
        render("popup","primary")
        first,_ = read()
        observe("first-read",None,1)
        answer(first,ledger(80))
        wait("primary","Вход 80")
        observe("ready",80,1)
        settle("navigation_changed")
        no_more(.08)
        settle("session_opened")
        second,_ = read()
        observe("pending",80,2)
        answer(second,None)
        no_more(.18)
        observe("cache-miss",80,2)
        settle()
        third,_ = read()
        failed = answer(third,{"error":"temporary"},503)
        no_more(.25)
        for name in ("session_opened","run_settled"):
            settle(name)
            no_more(.08)
        observe("backoff",80,3)
        fourth,at = read(timeout=7)
        assert at-failed >= 4.90, ("early retry",at-failed)
        observe("retry-pending",80,4)
        answer(fourth,ledger(92))
        wait("primary","Вход 92")
        observe("recovered",92,4)
        settle()
        fifth,_ = read()
        answer(fifth,{"requests":[]})
        wait("primary","Вход —")
        observe("empty-ledger",None,5)
        settle()
        sixth,_ = read()
        answer(sixth,ledger(94))
        wait("primary","Вход 94")
        observe("active",94,6)
        render("badge","kept")
        send("close",view="primary")
        observe("one-reader",94,6)
        # The final metric view is rebound, not closed. Page/preview do not poll.
        render("page","kept")
        settle()
        no_more(.15)
        render("popup","reopened")
        seventh,_ = read()
        observe("reopened",None,7)
        answer(seventh,ledger(96))
        wait("reopened","Вход 96")
        observe("reloaded",96,7)
        # Stress re-negotiation on the same worker. This synthetic extra
        # handshake is not an assertion about how often Desktop sends hello.
        send("hello",protocol=1,features=config["required_features"],workspace="/fixture")
        observe("offline",None,7)
        no_more(.06)
        send("hello",protocol=1,features=config["required_features"],workspace="/fixture",
             server={"origin":f"http://127.0.0.1:{server.server_port}","token":"fixture"})
        render("popup","online")
        eighth,_ = read()
        observe("reconnected",None,8)
        answer(eighth,ledger(98))
        wait("online","Вход 98")
        observe("restored",98,8)
        no_more(.06)
        child.stdin.close()
        assert child.wait(timeout=3)==0 and not child.stderr.read()
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()

with http.server.ThreadingHTTPServer(("127.0.0.1",0), Handler) as server:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with tempfile.TemporaryDirectory() as tmp:
        run(server,tmp)
    server.shutdown()
