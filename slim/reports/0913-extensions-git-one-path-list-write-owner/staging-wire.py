#!/usr/bin/env python3
"""Real Rust Git extension against an isolated loopback API. No repository is touched."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import time
import urllib.parse

package, fixture = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
spec = importlib.util.spec_from_file_location("stock_git_wire", fixture)
wire = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(wire)

partial = "src/каталог:🧪.rs"
done = "b/готово.md"
loose = "a/changes.txt"
fresh = "только-новый.txt"
conflict = "C:\\mix:merge.rs"
rows = [
    (partial, "modified", "modified", "modified"),
    (done, "modified", "modified", None),
    (loose, "deleted", None, "deleted"),
    (fresh, "untracked", None, "untracked"),
    (conflict, "conflict", "conflict", "conflict"),
]
snapshot = dict(wire.changes(), entries=[
    dict(path=path, status=status, staged=staged, unstaged=unstaged,
         added=1, deleted=2, revision="fixture:"+path)
    for path,status,staged,unstaged in rows
])
postings = []
raw_frames = {}
class Raw:
    def __getattr__(self, attr):
        return getattr(json, attr)
    def loads(self, data, *args, **kwargs):
        message = json.loads(data, *args, **kwargs)
        if isinstance(message, dict) and message.get("type") == "view":
            raw_frames[id(message)] = data.rstrip("\n").encode()
        return message
wire.json = Raw()

class Api(wire.Api):
    def send_json(self, value, code=200):
        body = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except BrokenPipeError:
            pass  # process already closed a speculative read
    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(url.query)
        assert self.headers.get("Authorization") == "Bearer fixture"
        assert query.get("session_dir") == ["/fixture"], (url, query)
        if url.path != "/workspace/changes":
            try:
                return super().do_GET()
            except BrokenPipeError:
                return  # reader shut down after the witnessed action
        self.send_json(snapshot)
    def do_POST(self):
        assert self.headers.get("Authorization") == "Bearer fixture"
        body = self.rfile.read(int(self.headers["Content-Length"]))
        postings.append((self.path, body))
        assert json.loads(body).get("session_dir") == "/fixture"
        if json.loads(body).get("paths") == ["expect-service-error"]:
            self.send_json({"error":"injected Git write refusal"},409)
        else:
            self.send_json(snapshot)

wire.Api = Api
def tree_arg(identity, event="check"):
    return {"id":identity, "event":event}

# The tuple is group, source action, click payload, expected route, expected payload.
cases = [
    ("status","tree",tree_arg("file:"+partial),"stage",{"paths":[partial]}),
    ("status","tree",tree_arg("file:"+done),"unstage",{"paths":[done]}),
    ("status","tree",tree_arg("file:"+loose),"stage",{"paths":[loose]}),
    ("status","tree",tree_arg("file:"+fresh),"stage",{"paths":[fresh]}),
    ("status","tree",tree_arg("file:"+conflict),"stage",{"paths":[conflict]}),
    ("status","tree",tree_arg(partial),"stage",{"paths":[partial]}),
    ("status","tree",tree_arg("section:tracked"),"stage",{"paths":[partial,loose]}),
    ("status","tree",tree_arg("section:new"),"stage",{"paths":[fresh]}),
    ("status","tree",tree_arg("section:conflicts"),"stage",{"paths":[conflict]}),
    ("status","tree",tree_arg("section:staged"),None,None),
    ("staging","tree",tree_arg("staged:"+partial),"unstage",{"paths":[partial]}),
    ("staging","tree",tree_arg("unstaged:"+partial),"stage",{"paths":[partial]}),
    ("staging","tree",tree_arg("section:staged"),"unstage",{"paths":[partial,done]}),
    ("staging","tree",tree_arg("section:unstaged"),"stage",{"paths":[partial,loose,fresh]}),
    ("staging","tree",tree_arg("section:tracked"),None,None),
    ("status","tree",tree_arg("file:missing"),None,None),
    ("status","tree",tree_arg("section:unknown"),None,None),
    ("status","tree",tree_arg("section:tracked","collapse"),None,None),
    ("status","tree",tree_arg("file:"+loose,"unrecognized"),None,None),
    ("status","stage",partial,"stage",{"paths":[partial]}),
    ("status","stage",["", partial, 0, partial, [], loose],"stage",{"paths":["",partial,partial,loose]}),
    ("status","unstage",[done,None,partial],"unstage",{"paths":[done,partial]}),
    ("status","discard",[loose,False,done],"discard",{"paths":[loose,done]}),
    ("status","discard_tracked",None,"discard",{"paths":[partial,done,loose]}),
    ("status","stage",{},None,None),
    ("status","unstage",[],None,None),
    ("status","discard",[None,{},5],None,None),
    ("status","stage_all",None,"stage",{"all":True}),
    ("status","unstage_all",None,"unstage",{"all":True}),
    ("status","discard_all",None,"discard",{"all":True}),
    ("status","discard","expect-service-error","discard",{"paths":["expect-service-error"]}),
]

stable = []
def changed_tree(message):
    return message.get("view") == "panel" and message.get("type")=="view" and any(
        node.get("id") == "changes" for node in wire.walk(message["root"])
    )

def ready_panel(message):
    if not changed_tree(message):
        return False
    nodes = tuple(wire.walk(message["root"]))
    return any(n.get("hint") == "Переключить ветку" for n in nodes) and any(
        n.get("action") == "uncommit" for n in nodes
    )

def packet_bytes(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":")).encode()

with tempfile.TemporaryDirectory(prefix="git-staging-") as temp, wire.api_server() as api:
    wire.TEST_WIRE = Path(temp)
    for ix,(group,action,value,route,fields) in enumerate(cases):
        process = wire.Process(package,f"http://127.0.0.1:{api.server_port}")
        try:
            process.send({"type":"context","session_dir":"/fixture","workspace":"/fixture-worktree"})
            process.send({"type":"render","surface":"panel","view":"panel","session_dir":"/fixture"})
            initial = process.wait(ready_panel)
            stable.append(raw_frames[id(initial)])
            current = 10
            if group == "staging":
                process.action("panel","group","staging",current)
                initial = process.wait(lambda m: ready_panel(m) and m.get("sequence")==current)
                stable.append(raw_frames[id(initial)])
                current += 1
            start = len(postings)
            process.action("panel", action, value, current)
            frame = process.wait(lambda m: ready_panel(m) and m.get("sequence")==current)
            if route:
                if action == "tree":
                    target = value["id"]
                    for node in wire.walk(frame["root"]):
                        for row in node.get("rows", []):
                            if row.get("id") == target and not target.startswith("section:"):
                                assert row["selected"] is True, (ix, row)
                deadline = time.monotonic()+4
                while len(postings) == start and time.monotonic()<deadline:
                    time.sleep(.002)
                assert postings[start:] == [("/workspace/"+route+"?session_dir=%2Ffixture",packet_bytes({"session_dir":"/fixture",**fields}))], (ix,postings[start:])
            else:
                # The action's sequence is acknowledged above. Leave the loopback
                # process live for a background submission to become observable.
                time.sleep(.055)
                assert not postings[start:], (ix,postings[start:])
            if fields is not None and fields.get("paths")==["expect-service-error"]:
                def refusal(message):
                    return ready_panel(message) and any(
                        "injected Git write refusal" in str(node.get("text",""))
                        for node in wire.walk(message["root"])
                    )
                result = process.wait(refusal)
                stable.append(raw_frames[id(result)])
        finally:
            process.close()
        assert len(postings)-start == int(route is not None), (ix,postings[start:])
        raw_frames.clear()

frames = b"\n".join(stable) + b"\n"
requests = b"\n".join(path.encode()+b" "+data for path,data in postings)+b"\n"
print(len(cases),len(postings),len(requests),hashlib.sha256(requests).hexdigest(),
      len(stable),len(frames),hashlib.sha256(frames).hexdigest())
