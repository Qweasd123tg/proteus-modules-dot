"""Compare the stock and patched Context binaries using inert local fixtures."""
import contextlib
import copy
import http.server
import json
import pathlib
import shutil
import sys
import tempfile
import threading
import urllib.parse

ext, stock, patched = map(lambda path: pathlib.Path(path).resolve(), sys.argv[1:])
sys.path.insert(0, str(ext / "tests"))
from wire import Api, Process, context, state, walk  # noqa: E402
import wire  # noqa: E402


class LocalContext(Api):
    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        assert url.path == "/context" and self.headers.get("Authorization") == "Bearer fixture"
        session = urllib.parse.parse_qs(url.query)["session_dir"][0]
        self.server.reads.append(session)
        if self.server.fail:
            self.send_error(503, "Synthetic context unavailable")
            return
        fixture = context()
        fixture["diagnostics"] = [f"read {len(self.server.reads)} from {session}"]
        fixture["latest_compaction"]["report"]["user_message_replacements"] = ["hidden lineage 🚧"]
        data = json.dumps(fixture).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


def exercise(binary):
    with tempfile.TemporaryDirectory() as root, contextlib.ExitStack() as stack:
        root = pathlib.Path(root)
        wire.TEST_WIRE = root / "wire"
        manifest = json.loads((ext / "packages/context/extension.json").read_text())
        manifest["command"] = ["./context"]
        (root / "extension.json").write_text(json.dumps(manifest))
        shutil.copy2(binary, root / "context")
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), LocalContext)
        server.reads = []
        server.fail = False
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        stack.callback(server.server_close)
        stack.callback(server.shutdown)
        proc = Process(root, f"http://127.0.0.1:{server.server_port}")
        stack.callback(proc.close)
        views = []

        def record(frame, index, session):
            assert frame["session_dir"] == session, frame
            strings = [node.get("text") for node in walk(frame["root"])]
            assert f"read {index} from {session}" in strings, strings
            assert "hidden lineage 🚧" not in json.dumps(frame, ensure_ascii=False)
            assert len(server.reads) == index, server.reads
            views.append(frame)
            return frame["root"]

        def wait_popup(session):
            return proc.wait(lambda frame: frame.get("type") == "view"
                             and frame.get("view") == "popup"
                             and frame.get("session_dir") == session)

        original = record(proc.render("popup"), 1, "/session")
        same = state()
        same["activity"] = {"status": "running"}
        proc.send({"type": "session_snapshot", "session_dir": "/session", "state": same, "entries": []})
        assert record(wait_popup("/session"), 1, "/session") == original
        changed = copy.deepcopy(same)
        changed["context"]["used"] += 1
        proc.send({"type": "session_snapshot", "session_dir": "/session", "state": changed, "entries": []})
        record(wait_popup("/session"), 2, "/session")
        proc.send({"type": "close", "view": "popup"})
        record(proc.render("popup"), 3, "/session")
        proc.send({"type": "close", "view": "popup"})
        other = "/session\nother"
        proc.send({"type": "context", "workspace": "/workspace", "session_dir": other})
        proc.send({"type": "session_snapshot", "session_dir": other, "state": changed, "entries": []})
        proc.send({"type": "render", "surface": "popup", "view": "popup", "session_dir": other})
        record(wait_popup(other), 4, other)
        proc.send({"type": "session_snapshot", "session_dir": other, "state": changed, "entries": []})
        previous = record(wait_popup(other), 4, other)
        retry = copy.deepcopy(changed)
        retry["context"]["used"] += 1
        snapshot = {"type": "session_snapshot", "session_dir": other, "state": retry, "entries": []}
        server.fail = True
        proc.send(snapshot)
        failure = wait_popup(other)
        assert len(server.reads) == 5, server.reads
        assert failure["root"]["children"][-1] == previous, failure
        views.append(failure)
        server.fail = False
        proc.send(snapshot)
        record(wait_popup(other), 6, other)
        return views, server.reads


old = exercise(stock)
new = exercise(patched)
assert old == new
print(json.dumps({"matching_view_frames": len(new[0]), "addressed_reads_each": new[1]}, ensure_ascii=False))
