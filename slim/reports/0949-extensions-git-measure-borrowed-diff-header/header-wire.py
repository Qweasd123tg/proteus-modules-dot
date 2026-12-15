#!/usr/bin/env python3
"""Actual Git worker on controlled read-only status/diff routes."""
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import threading
import urllib.parse

package, fixture = [Path(value).resolve() for value in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("git_fixture", fixture)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)
LIMIT = 4 * 1024 * 1024
LIST_PATH = "src/файл 🧪.rs"
REPLY_PATH = 'src/ответ "\\路径\r\n\t.txt'
STATUS = "custom λ\u0001"
PATCH = "+обычный текст"
REQUESTS, RAW = [], {}
FRAMES = BYTES = 0
DIGEST = hashlib.sha256()


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


class Frames:
    def __getattr__(self, name):
        return getattr(json, name)

    def loads(self, data):
        value = json.loads(data)
        if isinstance(value, dict) and value.get("type") == "view":
            RAW[id(value)] = data.rstrip("\n").encode()
        return value


wire.json = Frames()


class Api(wire.Api):
    def send_value(self, status, value):
        body = value if isinstance(value, bytes) else compact(value)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        assert query.get("session_dir") == ["/session"], query
        assert self.headers.get("Authorization") == "Bearer fixture"
        REQUESTS.append((parsed.path, query))
        if parsed.path == "/workspace/changes":
            assert set(query) == {"session_dir"}
            return self.send_value(200, SNAPSHOT)
        assert parsed.path == "/workspace/diff", parsed
        assert query == {"path": [LIST_PATH], "session_dir": ["/session"]}
        if GATE is not None:
            assert GATE.wait(3), "worker did not publish its placeholder"
        return self.send_value(*REPLY)

    def do_POST(self):
        REQUESTS.append(("UNEXPECTED POST", self.path))
        self.send_value(403, {"error": "read-only fixture"})


wire.Api = Api


def render(worker, view, argument):
    worker.send({"type": "render", "surface": "document", "view": view,
                 "argument": argument, "session_dir": "/session"})


def diff_view(worker, view, goal):
    def ready(frame):
        return (frame.get("type") == "view" and frame.get("view") == view
                and any(goal(node) for node in wire.walk(frame["root"])))
    return worker.wait(ready)


def diff_nodes(frame):
    return [node for node in wire.walk(frame["root"]) if node.get("type") == "diff"]


def add(frame):
    global FRAMES, BYTES
    raw = RAW[id(frame)] + b"\n"
    DIGEST.update(raw)
    FRAMES += 1
    BYTES += len(raw)


def status_header(path, message):
    return {"path": path, "status": STATUS, "message": message}


def setup(reply, kind, gate=None):
    global SNAPSHOT, REPLY, GATE
    SNAPSHOT = {"repository": True, "entries": [
        {"path": LIST_PATH, "status": STATUS, "revision": "one"}
    ], "added": 1, "deleted": 0, "truncated": False}
    REPLY, GATE = (kind, compact(reply)), gate


def make_payload(charged_size):
    pattern = '"\\𐐷λ\u0000\t\n'
    full, tail = divmod(charged_size - 2, len(compact(pattern)) - 2)
    text = (pattern*full) + ("a"*tail)
    assert len(compact(text)) == charged_size
    return text


def check_requests(start):
    counts = Counter(path for path, _ in REQUESTS[start:])
    assert counts == Counter({"/workspace/changes": 1, "/workspace/diff": 1}), counts


with tempfile.TemporaryDirectory(prefix="git-header-") as temp, wire.api_server() as server:
    wire.TEST_WIRE = Path(temp)
    origin = f"http://127.0.0.1:{server.server_port}"
    for step in [-1, 0, 1]:
        raw_header = status_header(REPLY_PATH, None)
        left = LIMIT - 32 - len(compact(raw_header))
        text = make_payload(left + step)
        setup({"path": REPLY_PATH, "kind": "text", "patch": text, "revision": "one"}, 200)
        start = len(REQUESTS)
        worker = wire.Process(package, origin)
        try:
            # Wait on the one file request before aggregate rendering. This
            # isolates escaped byte admission from concurrent GET transport.
            render(worker, "prior", LIST_PATH + " · diff")
            prior = diff_view(worker, "prior", lambda node: node.get("patch") == text)
            single, = diff_nodes(prior)
            assert single["files"] == [raw_header], single["files"]
            add(prior)
            render(worker, "page", "Все изменения")
            if step <= 0:
                final = diff_view(worker, "page", lambda node: node.get("patch") == text + "\n")
                accepted, = diff_nodes(final)
                assert accepted["files"] == [raw_header]
            else:
                final = diff_view(worker, "page", lambda node:
                                  "превышает предел объёма" in str(node.get("text", "")))
                assert not diff_nodes(final)
            add(final)
        finally:
            worker.close()
        check_requests(start)
        RAW.clear()

    for kind, wire_label, code, reply_path in [
        ("text", None, 200, REPLY_PATH),
        ("binary", "Двоичный файл", 200, REPLY_PATH),
        ("too_large", "Diff превышает предел 512 КБ", 200, REPLY_PATH),
        ("unavailable", "Diff недоступен", 503, LIST_PATH),
    ]:
        gate = threading.Event()
        setup({"path": REPLY_PATH, "kind": kind, "patch": PATCH if kind == "text" else None,
               "revision": "one"}, code, gate)
        start = len(REQUESTS)
        worker = wire.Process(package, origin)
        try:
            render(worker, "page", "Все изменения")
            loading = diff_view(worker, "page", lambda node:
                node.get("files") == [status_header(LIST_PATH, "Загрузка…")])
            add(loading)
            gate.set()
            final = diff_view(worker, "page", lambda node:
                node.get("files") == [status_header(reply_path, wire_label)])
            difference, = diff_nodes(final)
            expected = PATCH + "\n" if kind == "text" else ""
            assert difference["patch"] == expected
            add(final)
        finally:
            gate.set()
            worker.close()
        check_requests(start)
        RAW.clear()

print(7, FRAMES, BYTES, DIGEST.hexdigest(), len(REQUESTS))
