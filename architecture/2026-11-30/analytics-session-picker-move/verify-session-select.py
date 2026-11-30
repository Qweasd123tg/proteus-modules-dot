"""Compare the exact views from both analytics extensions against a local fixture."""
import contextlib
import http.server
import json
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import urllib.parse

ext, bins = map(lambda value: Path(value).resolve(), sys.argv[1:])
sys.path.insert(0, str(ext / "tests"))
import wire  # noqa: E402

SESSIONS = [
    {"session_dir": "/session", "preview": "Initial 🧪", "message_count": 3},
    {"session_dir": "/session", "preview": "second duplicate", "message_count": 7},
    {"session_dir": "/other", "preview": "λ" * 65, "message_count": 11},
    {"session_dir": 37, "preview": "", "message_count": "bad"},
    {"preview": "missing identifier"},
] + [{"session_dir": f"/rest/{number}", "preview": "fixture", "message_count": number}
     for number in range(2048)]


class AnalyticsApi(wire.Api):
    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        assert self.headers.get("Authorization") == "Bearer fixture"
        query = urllib.parse.parse_qs(url.query)
        self.server.reads.append((url.path, query.get("session_dir", [None])[0]))
        if url.path == "/sessions":
            data = json.dumps(SESSIONS).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data)
        else:
            super().do_GET()

    def log_message(self, *_):
        pass


def exercise(identity, flavor):
    with tempfile.TemporaryDirectory() as root, contextlib.ExitStack() as stack:
        root = Path(root)
        wire.TEST_WIRE = root / "wire"
        manifest = json.loads((ext / f"packages/{identity}/extension.json").read_text())
        manifest["command"] = [f"./{identity}"]
        (root / "extension.json").write_text(json.dumps(manifest))
        shutil.copy2(bins / f"{identity}-{flavor}", root / identity)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), AnalyticsApi)
        server.reads = []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        stack.callback(server.server_close)
        stack.callback(server.shutdown)
        process = wire.Process(root, f"http://127.0.0.1:{server.server_port}")
        stack.callback(process.close)
        def verify(frame, selected, title):
            picker = next(node for node in wire.walk(frame["root"]) if node.get("id") == "session")
            assert picker["label"] == title, picker["label"]
            assert len(picker["options"]) == len(SESSIONS)
            assert [choice["value"] for choice in picker["options"]] == [
                session.get("session_dir") for session in SESSIONS]
            assert [choice["value"] for choice in picker["options"] if choice["selected"]] == selected
            return frame

        first = verify(process.render("page"), ["/session", "/session"], "Initial 🧪 · 3 сообщ.")
        process.action("page", "session", "/other", sequence=first["sequence"])
        second = verify(process.wait(lambda item: item.get("type") == "view" and item.get("view") == "page"),
                        ["/other"], "λ" * 60 + " · 11 сообщ.")
        assert [session for path, session in server.reads if path == "/sessions"] == ["/session", "/other"]
        return [first, second], server.reads


if __name__ == "__main__":
    for extension in ("analysis", "usage"):
        assert exercise(extension, "stock") == exercise(extension, "patched")
    print("2 extensions; 4 identical complete frames and exact HTTP addressing; 2053 options per view")
