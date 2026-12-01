"""Compare two packaged Files workers using the upstream local wire fixture."""
import contextlib
import hashlib
import http.server
import json
from pathlib import Path
import sys
from threading import Thread
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve() / "tests"))
import wire

class Api(wire.Api):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/workspace/list":
            return super().do_GET()
        query = parse_qs(url.query)
        folder = query.get("path", [""])[0]
        self.server.list_reads.append((folder, query["session_dir"][0]))
        children = {
            "": [("src", "directory"), ("sample.py", "file")],
            "src": [("lib", "directory"), ("tests", "directory")],
            "src/lib": [("mod.rs", "file")],
            "src/tests": [("test.rs", "file")],
        }[folder]
        data = {"path": folder, "entries": [
            {"name": name, "path": f"{folder}/{name}".lstrip("/"), "kind": kind}
            for name, kind in children
        ], "truncated": False, "workspace_path": "/workspace"}
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

def run(package):
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api) as server:
        server.list_reads = []
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        with contextlib.ExitStack() as stack:
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            process = wire.Process(package.resolve(), f"http://127.0.0.1:{server.server_port}")
            stack.callback(process.close)
            process.render("panel")
            start = len(server.list_reads)
            process.action("panel", "expand-all", "src")
            message = process.wait(lambda m: m.get("view") == "panel" and m.get("sequence") == 1)
            rows = message["root"]["children"][-1]["rows"]
            assert [r["label"] for r in rows] == ["workspace", "src", "lib", "mod.rs", "tests", "test.rs", "sample.py"], rows
            assert rows[1]["expanded"] is True
            reads = server.list_reads[start:]
            assert reads == [("src/lib", "/session"), ("src/tests", "/session")], reads
            return [message, reads]

before, after = [run(Path(arg)) for arg in sys.argv[1:]]
assert before == after
print(json.dumps({"frames": 1, "expanded_panel_reads": len(after[1]),
                  "decoded_result_sha256": hashlib.sha256(json.dumps(after, ensure_ascii=False).encode()).hexdigest()}))
