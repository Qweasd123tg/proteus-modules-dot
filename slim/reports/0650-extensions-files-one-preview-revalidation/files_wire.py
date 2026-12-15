"""Run from the Extensions source root: python3 FILES_WIRE PATH_TO_FILES_PACKAGE."""
import collections
import http.server
import json
from pathlib import Path
import sys
import threading
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path.cwd() / "tests"))
from wire import Process

path = "книга/🟢.md"
reads = collections.Counter()


class Fixture(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        session = query["session_dir"][0]
        assert session in ("/session", "/second"), query
        reads[session, url.path] += 1
        if url.path == "/workspace/changes/paths":
            data = {"repository": True, "entries": [{"status": "modified", "path": path}]}
        else:
            assert query["path"] == [path], query
            assert url.path in ("/workspace/file", "/workspace/diff"), url
            data = {"kind": "text", "text": "# Текст " + session, "patch": "+Патч " + session}
        raw = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def check(session):
    for view in ["left", "right"]:
        proc.send({"type": "render", "session_dir": session, "surface": "document",
                   "view": view, "argument": path})
        proc.wait(lambda msg: msg.get("session_dir") == session and msg.get("view") == view
                  and msg["root"]["children"][-1].get("source") == "# Текст " + session)
    # For each action compare the settled, addressed frame on both mounts;
    # loading and asynchronous Git redraws may interleave differently.
    for seq, mode in enumerate(["source", "file", "diff", "source", "file"] * 4, 1):
        active = "left" if seq % 2 else "right"
        proc.action(active, "document-mode", [path, mode], sequence=seq)
        kind, key, text = {"source": ("code", "text", "# Текст " + session),
                           "file": ("content", "source", "# Текст " + session),
                           "diff": ("diff", "patch", "+Патч " + session)}[mode]
        ready = {}
        while len(ready) != 2:
            msg = proc.wait(lambda row: row.get("type") == "view" and row.get("session_dir") == session)
            view = msg["view"]
            if view == active and msg["sequence"] != seq:
                continue
            widget = msg["root"]["children"][-1]
            if widget["type"] != kind:
                continue
            assert widget[key] == text
            buttons = msg["root"]["children"][0]["children"]
            assert [item["value"] for item in buttons if item["selected"]] == [[path, mode]]
            ready[view] = msg
        assert set(ready) == {"left", "right"}
        print(json.dumps(ready, sort_keys=True, ensure_ascii=False))
    for view in ["right", "left"]:
        proc.send({"type": "close", "view": view})


with http.server.HTTPServer(("127.0.0.1", 0), Fixture) as server:
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
    thread.start()
    try:
        proc = Process(Path(sys.argv[1]).resolve(), f"http://127.0.0.1:{server.server_port}")
        try:
            for session in ["/session", "/second"]:
                check(session)
        finally:
            proc.close()
    finally:
        server.shutdown()
        thread.join()
assert reads == collections.Counter({(session, route): 1 for session in ("/session", "/second")
                                    for route in ("/workspace/file", "/workspace/diff", "/workspace/changes/paths")}), reads
print(json.dumps(sorted(reads.items())))
