#!/usr/bin/env python3
"""Read-only Git worker: commit label projection and Desktop command envelopes on a mock."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import urllib.parse

package, fixture = map(lambda a: Path(a).resolve(), sys.argv[1:])
spec = importlib.util.spec_from_file_location("stock_git_wire", fixture)
wire = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(wire)

root_hash = "a"*40
advertised = "b"*64
label = "точно-из-журнала"
parents = [
    "", "1", "123456", "1234567", "12345678", "01234567"*5, "fedcba9876543210"*4,
    "λ", "λ"*6, "λ"*7, "λ"*8, "абвгдеёж", "🧬аб🌱гёжд", "e\u0301è宇🚀ã𝟙ê",
    "🎨👨\u200d👩\u200d👦xü", "AÉ🇷🇺🍵З☕↔В", "abcdef🧬g", "abcdefg🧪", "§7-01234", advertised,
]
extra_rows = [None, False, 14, {"label":"not a string"}, ["skip"]]
reads = []
raw = {}

class Raw:
    def __getattr__(self, attr):
        return getattr(json, attr)
    def loads(self, data, *a, **kw):
        value = json.loads(data, *a, **kw)
        if isinstance(value, dict) and value.get("type") in {"view","open_document"}:
            raw[id(value)] = data.rstrip("\n").encode()
        return value

wire.json = Raw()

def commit(oid, *, short, parents):
    return dict(hash=oid, short=short, summary="fixture", author="Synthetic",
                email="fixture@example.invalid", time=1700000000, parents=parents, refs=[])

class Api(wire.Api):
    def do_GET(self):
        assert self.headers.get("Authorization") == "Bearer fixture"
        url = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(url.query)
        assert query["session_dir"] == ["/one"]
        reads.append((url.path, list(query.items()), self.headers.get("X-Proteus-Commit-View")))
        if url.path == "/workspace/commit":
            assert query["hash"] == [root_hash]
            data = {
                **commit(root_hash, short="aaaaaaa", parents=parents+extra_rows),
                "patch":"", "files":[], "body":"fixture body", "truncated":False,
                "files_truncated":False,
            }
        elif url.path == "/workspace/changes/refs":
            data = {"refs_revision":"fixture"}
        elif url.path == "/workspace/log":
            assert query["all"] == ["true"] and query["skip"] == ["0"]
            data = {"head":advertised, "entries":[commit(advertised,short=label,parents=[])],
                    "has_more":False}
        else:
            raise AssertionError((url,query))
        out = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(out)))
        self.end_headers()
        self.wfile.write(out)
    def do_POST(self):
        raise AssertionError("this fixture has no write routes")

wire.Api = Api
frames = []
def mark(message):
    frames.append(raw[id(message)]+b"\n")
def walk(message):
    return tuple(wire.walk(message.get("root",{})))

with tempfile.TemporaryDirectory(prefix="git-short-") as folder, wire.api_server() as api:
    wire.TEST_WIRE = Path(folder)
    process = wire.Process(package,f"http://127.0.0.1:{api.server_port}")
    def mount(view, argument):
        process.send({"type":"render","view":view,"surface":"document","context":"test",
                      "session_dir":"/one","argument":argument})
    def open_command(value, action, expected, sequence):
        process.action("commit",action,value,sequence)
        cmd = process.wait(lambda m:m.get("type")=="open_document")
        assert cmd == {"type":"open_document","context":"test","view":"commit",
                       "argument":"Коммит "+expected,"preview": action=="open_commit", "focus":True}, cmd
        mark(cmd)
    try:
        process.send({"type":"context","context":"test","session_dir":"/one","workspace":"/synthetic"})
        mount("commit","Коммит "+root_hash)
        frame=process.wait(lambda m:m.get("view")=="commit" and any(n.get("type")=="person" for n in walk(m)))
        labels=[(n["label"],n["value"],n["variant"],n["hint"]) for n in walk(frame)
                if n.get("type")=="button" and n.get("action")=="open_commit"]
        assert labels==[(x[:7], x, "ghost","Открыть родительский коммит") for x in parents], labels
        mark(frame)
        # Missing/non-string/empty values must not generate commands.
        for seq,value in enumerate(["", None, 12, []],1):
            process.action("commit","open_commit",value,seq)
        for seq,parent in enumerate(parents[1:],5):
            open_command(parent,"open_commit",parent[:7],seq)
        # After loading Graph, a known exact OID continues using the server label,
        # while the parent button itself is a fixed seven-scalar preview.
        mount("graph","Граф коммитов")
        frame=process.wait(lambda m:m.get("view")=="graph" and any(n.get("type")=="lanes" for n in walk(m)))
        assert any(c==label for n in walk(frame) if n.get("type")=="lanes"
                   for row in n["rows"] for c in row["cells"]), frame
        mark(frame)
        open_command(advertised,"keep_commit",label,80)
        open_command("B"*64,"open_commit","B"*7,81)
    finally:
        process.close()

assert [row[0] for row in reads]==["/workspace/commit","/workspace/changes/refs","/workspace/log"], reads
assert all(row[2] is None for row in reads),reads
assert len([frame for frame in process.wire if frame.get("type")=="open_document"])==len(parents)+1
out = b"".join(frames)
req = json.dumps(reads,ensure_ascii=False,separators=(",",":")).encode()
print(len(parents),len(frames),len(out),hashlib.sha256(out).hexdigest(),len(reads),hashlib.sha256(req).hexdigest())
