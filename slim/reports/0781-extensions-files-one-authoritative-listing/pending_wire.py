"""Delayed synthetic directory replies exercised through a real Files binary."""
import collections
import hashlib
import http.server
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import threading
import urllib.parse

source, *packages = [Path(p).resolve() for p in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("stock_wire", source)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    frontier = 0
    trace = collections.defaultdict(list)
    advance = threading.Condition()

    def set_frontier(self, edge):
        with self.advance:
            self.frontier = edge
            self.advance.notify_all()


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(url.query)
        session = query.get("session_dir", [None])[0]
        server = self.server
        if session not in ("/session", "/sibling-session"):
            self.send_error(404)
            return
        if url.path == "/workspace/list":
            path = query.get("path", [""])[0]
            depth = 0 if not path else 1 + path.count("/")
            assert not path or path == "late" + "/β" * (depth - 1), path
            assert depth <= 6, path
            with server.advance:
                server.trace[session].append(path)
                ready = server.advance.wait_for(lambda: depth <= server.frontier or session == "/sibling-session", timeout=4)
            if not ready:
                self.send_error(503)
                return
            name = ("late" if depth == 0 else "β") if depth < 6 else "leaf.txt"
            entry = {"name":name, "path": f"{path}/{name}".lstrip("/"), "kind":"directory" if depth < 6 else "file"}
            rows = [entry]
            if depth == 0:
                rows.append({"name": "companion.txt", "path": "companion.txt", "kind":"file"})
            result = {"entries":rows, "workspace_path":"/folder", "truncated":False}
        elif url.path in ("/workspace/changes", "/workspace/status"):
            result = {"repository":False,"truncated":False,"entries":[]}
        else:
            self.send_error(404)
            return
        payload = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *_):
        pass


def run(package):
    frames = []
    with tempfile.TemporaryDirectory(prefix="proteus-files-wire-") as directory:
        wire.TEST_WIRE = Path(directory)
        for cancelled in (False, True):
            server = Server(("127.0.0.1", 0), Handler)
            server.trace = collections.defaultdict(list)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            proc = wire.Process(package, f"http://127.0.0.1:{server.server_port}")

            def render(view="primary", context="fixture", session="/session"):
                proc.send({"type":"render","context":context,"surface":"panel",
                           "view":view,"session_dir":session})

            def act(event):
                proc.action("primary","files",{"id":"late","event":event})

            def wait(depth, opened=False, *, leaf=False, view="primary"):
                def matches(frame):
                    if frame.get("view") != view or frame.get("type") != "view":
                        return False
                    rows = next((node["rows"] for node in wire.walk(frame["root"]) if node["type"] == "tree"), [])
                    root = next((row for row in rows if row["id"] == "late"), {})
                    return (root.get("expanded") is opened
                         and root.get("label") == "late" + "/β" * depth
                         and any(row["id"].endswith("/leaf.txt") for row in rows) == leaf)
                frame = proc.wait(matches)
                frames.append(frame)

            try:
                render()
                wait(0)
                act("expand")
                wait(0, True)
                server.set_frontier(1)
                wait(1, True)
                if cancelled:
                    act("collapse")
                    wait(1)
                for depth in range(2,7):
                    server.set_frontier(depth)
                    if depth == 6 and cancelled:
                        continue
                    wait(depth if depth < 6 else 5, not cancelled,
                         leaf=depth == 6 and not cancelled)
                if cancelled:
                    act("expand")
                    wait(5, True, leaf=True)
                render("peer","peer")
                wait(5, True, leaf=True, view="peer")
                render("separate","separate","/sibling-session")
                wait(5, view="separate")
                proc.send({"type":"close","view":"primary"})
                render("reopened")
                wait(5, True, leaf=True, view="reopened")
                assert {"", "late", "late" + "/β" * 5} <= set(server.trace["/session"])
                assert {"", "late", "late" + "/β" * 4} <= set(server.trace["/sibling-session"])
            finally:
                server.set_frontier(6)
                proc.close()
                server.shutdown()
                server.server_close()
    data = json.dumps(frames, ensure_ascii=False, sort_keys=True, separators=(",",":")).encode()
    return len(frames), len(data), hashlib.sha256(data).hexdigest()


result = [run(package) for package in packages]
for item in result:
    print(*item)
assert len(set(result)) == 1, result
