#!/usr/bin/env python3
"""Compare real worker responses against inert loopback quota snapshots."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Queue
from urllib.parse import parse_qs, urlsplit
import json
import os
import subprocess
import sys
import threading

def bucket(id, **fields):
    return {"id": id, "windows": [{"id": "rolling", "used_percent": 40}], **fields}

warning = bucket("warning", allowed=False)
blocked = bucket("blocked", allowed=False, limit_reached=True)
info = {**blocked, "id": "advisory", "informational": True}
cases = {
    "normal": ([bucket("default")], "Лимиты: осталось 60%"),
    "warning": ([warning], "Использование недоступно"),
    "blocked": ([blocked], "Лимит исчерпан"),
    "order1": ([warning, blocked], "Лимит исчерпан"),
    "order2": ([blocked, warning], "Лимит исчерпан"),
    "info": ([info, bucket("default")], "Лимиты: осталось 60%"),
    "info_warning": ([info, warning], "Использование недоступно"),
    "info_only": ([info], "Лимиты модели"),
    "non_bool": ([bucket("strings", allowed="false", limit_reached="true")], "Лимиты: осталось 60%"),
}

class API(BaseHTTPRequestHandler):
    def do_GET(self):
        route = urlsplit(self.path)
        assert route.path == "/model/quota"
        assert self.headers.get("Authorization") == "Bearer fixture"
        case = parse_qs(route.query)["session_dir"][0].removeprefix("/")
        body = json.dumps({"observed_at": 1700000000, "buckets": cases[case][0]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass

def collect(exe, origin):
    result = []
    for case, (_, title) in cases.items():
        with subprocess.Popen([str(Path(exe).resolve())], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, env={**os.environ, "TZ": "UTC"}) as proc:
            messages = Queue()
            threading.Thread(target=lambda: [messages.put(line) for line in proc.stdout],
                             daemon=True).start()

            def send(**message):
                proc.stdin.write(json.dumps(message).encode() + b"\n")
                proc.stdin.flush()

            def wait(predicate):
                while True:
                    line = messages.get(timeout=5)
                    if predicate(json.loads(line)):
                        return line

            try:
                send(type="hello", protocol=4, features=["session.settings.v1"],
                     workspace="/tmp", server={"origin": origin, "token": "fixture"})
                send(type="render", context="fixture", view="badge", surface="badge", session_dir="/" + case)
                result.append(wait(lambda v: v.get("view") == "badge" and v.get("title") == title
                                   and any(s.startswith("Данные на ") for s in v.get("lines", []))))
                send(type="render", context="fixture", view="details", surface="popup", session_dir="/" + case)
                result.append(wait(lambda v: v.get("view") == "details" and v.get("type") == "view"))
            finally:
                proc.terminate()
                proc.wait(timeout=5)
    return result

if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), API) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            origin = f"http://127.0.0.1:{server.server_port}"
            before, after = (collect(exe, origin) for exe in sys.argv[1:])
            assert before == after
            print(f"{len(before)} identical frames, {sum(map(len, before))} bytes")
        finally:
            server.shutdown()
