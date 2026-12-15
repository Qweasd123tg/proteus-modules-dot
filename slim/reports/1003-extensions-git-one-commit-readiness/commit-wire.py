"""Public stdio + HTTP, covering successful and locally refused commit requests."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import urlsplit

package, wire = [Path(arg).resolve() for arg in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("stock_wire", wire)
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)

def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()

POSTS = []
frames = []
changes = w.changes

def status():
    output = changes()
    output["head"] = {"short":"bbbbbbb", "summary":"Merge topic"}
    output["entries"] = [{
        "path":"src/настройки.rs",
        "status":"modified", "staged":None, "unstaged":"modified",
        "added":3,"deleted":2
    }]
    return output

class Api(w.Api):
    def do_POST(self):
        assert urlsplit(self.path).path == "/workspace/commit", self.path
        assert self.headers["Authorization"] == "Bearer fixture"
        body = self.rfile.read(int(self.headers["Content-Length"]))
        POSTS.append((self.path, body.decode()))
        payload = encode({"error":"synthetic commit refused"})
        self.send_response(409)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

w.Api = Api
w.changes = status

def footer(frame):
    editors = [n for n in w.walk(frame["root"]) if n.get("type") == "panel_editor"]
    if not editors:
        return None
    field, bar = editors[0]["children"]
    return field, bar["children"][-1]

with tempfile.TemporaryDirectory(prefix="git-command-") as tmp, w.api_server() as server:
    w.TEST_WIRE = Path(tmp)
    p = w.Process(package, f"http://127.0.0.1:{server.server_port}")
    try:
        frame = p.render("panel", ready=footer)
        field, submit = footer(frame)
        assert field["value"] == "" and field["placeholder"] == "Обновить настройки.rs"
        assert submit["label"] == "Commit Tracked" and not submit["disabled"]
        frames.append(footer(frame))

        cases = [(" \t\n", False), ("", True), ("Текст\n\nв теле  ", True), ("\u00a0", False)]
        for seq, (typed, sent) in enumerate(cases, 1):
            before = len(POSTS)
            p.action("panel", "commit", typed, sequence=seq)
            message = "synthetic commit refused" if sent else "Нет сообщения коммита"
            frame = p.wait(lambda f: f.get("type") == "view" and f.get("view") == "panel"
                           and f.get("session_dir") == "/session" and footer(f) is not None
                           and footer(f)[0].get("value") == typed
                           and any(message in str(n.get("text","")) for n in w.walk(f["root"])))
            assert len(POSTS) == before + int(sent), (seq, before, POSTS)
            field, submit = footer(frame)
            assert field["value"] == typed and submit["disabled"] == (not sent)
            if sent:
                route, body = POSTS[-1]
                assert route == "/workspace/commit?session_dir=%2Fsession", route
                assert json.loads(body) == dict(session_dir="/session",
                    message=typed or "Обновить настройки.rs",amend=False,signoff=False,
                    no_verify=False,all_tracked=True),body
            frames.append(footer(frame))
    finally:
        p.close()
data=encode((frames, POSTS))
print(len(frames), len(POSTS), len(data), sha256(data).hexdigest())
