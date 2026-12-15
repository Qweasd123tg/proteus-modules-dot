#!/usr/bin/env python3
"""Read-only mixed ref corpus through actual History and Graph routes."""
from hashlib import sha256
from pathlib import Path
import importlib.util
import json
import sys
import tempfile
from urllib.parse import parse_qs, urlsplit

package, fixture = [Path(path).resolve() for path in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("wire", fixture)
wire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wire)

OID = "b" * 40
REFS = [None, {"kind":"head","name":"HEAD"}, {"kind":"branch","name":"main"},
        {"kind":"tag","name":"тег 🧪"}, {"kind":"tag","name":"same"},
        {"kind":"TAG","name":"unrecognized"}, {"kind":"remote","name":"origin/main"},
        {"kind":"tag","name":"same"}, {"kind":"tag","name":[]},
        {"kind":None,"name":"unknown kind"}, "wrong row"]
LOG = {"head":OID,"entries":[{"hash":OID,"short":"bbbbbbb","summary":"Selected synthetic",
        "email":"21+fixture@users.noreply.github.com","author":"Synthetic","parents":[],
        "refs":REFS}],"has_more":False}
requests = []
class Api(wire.Api):
    def do_GET(self):
        assert self.headers.get("Authorization") == "Bearer fixture"
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        if url.path != "/workspace/log":
            return super().do_GET()
        requests.append((query.get("all"), query.get("session_dir")))
        out = json.dumps(LOG).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_POST(self):
        raise AssertionError("no write routes in this fixture")

wire.Api = Api

def widget(frame, view, kind, row_kind):
    if frame.get("view") != view:
        return None
    for node in wire.walk(frame.get("root", {})):
        if node.get("type") == kind and node.get("rows") and any(row_kind in row for row in node["rows"]):
            return node
    return None

with tempfile.TemporaryDirectory(prefix="git-refs-") as work, wire.api_server() as api:
    wire.TEST_WIRE = Path(work)
    process = wire.Process(package, f"http://127.0.0.1:{api.server_port}")
    def mount(view, surface, argument=None):
        process.send({"type":"render","view":view,"surface":surface,"context":"test",
                      "session_dir":"/session","argument":argument})
    try:
        process.send({"type":"context","context":"test","session_dir":"/session","workspace":"/workspace"})
        mount("panel","panel")
        process.wait(lambda frame: frame.get("view") == "panel")
        process.action("panel", "tab", 1, sequence=1)
        branch = process.wait(lambda frame: widget(frame, "panel", "list", "chips"))
        row = widget(branch, "panel", "list", "chips")["rows"][0]
        assert row["chips"] == ["тег 🧪","same","same",""] and row["github_user_id"] == 21, row
        mount("graph","document","Граф коммитов")
        graph = process.wait(lambda frame: widget(frame, "graph", "lanes", "refs"))
        row = widget(graph, "graph", "lanes", "refs")["rows"][0]
        assert [x["label"] for x in row["refs"]] == [
            val.get("name") if isinstance(val,dict) and isinstance(val.get("name"),str) else ""
            for val in REFS
        ], row
        assert row["github_user_id"] == 21, row
    finally:
        process.close()
assert requests[-1] == (["true"], ["/session"]) and requests[:-1] and all(r == (["false"], ["/session"]) for r in requests[:-1]), requests
data = "".join(json.dumps(f, ensure_ascii=False)+"\n" for f in (branch, graph)).encode()
print(len(REFS), len(set(x[0][0] for x in requests)), len(data), sha256(data).hexdigest())
