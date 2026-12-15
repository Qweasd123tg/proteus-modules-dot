"""Run from a built extension checkout: python3 <path>/revision_wire.py packages/git > trace."""
from pathlib import Path
import json, sys, urllib.parse
sys.path.insert(0, str(Path.cwd() / "tests"))
import wire

calls = []
rows = {}
texts = {}

def serve(self):
    assert self.headers["Authorization"] == "Bearer fixture"
    url = urllib.parse.urlsplit(self.path)
    query = urllib.parse.parse_qs(url.query)
    assert query["session_dir"] == ["/session"]
    if url.path == "/workspace/changes":
        calls.append("status")
        data = wire.changes()
        data["entries"] = [{"path": p, "revision": t, "status":"modified","unstaged":"modified"} for p,t in rows.items()]
    elif url.path == "/workspace/diff":
        name = query["path"][0]
        calls.append(name)
        data = {"path":name, "revision":rows[name],"kind":"text","patch":texts[name]}
    else:
        raise AssertionError(self.path)
    body = json.dumps(data).encode()
    self.send_response(200)
    self.send_header("Content-Type", "application/json")
    self.send_header("Content-Length", str(len(body)))
    self.end_headers()
    self.wfile.write(body)

def receive(process, path):
    reply = process.wait(lambda m: m.get("view")=="diff" and m["type"]=="view" and any(n.get("type")=="diff" for n in wire.walk(m["root"])))
    assert reply["session_dir"] == "/session"
    patch, = [node["patch"] for node in wire.walk(reply["root"]) if node.get("type")=="diff"]
    assert patch == texts[path], (patch, texts[path])
    print(json.dumps(reply, ensure_ascii=False))

wire.Api.do_GET = serve
for n in [1, 2, 3, 8, 16]:
    paths = [f"путь {index} 💡.rs" for index in range(n)]
    rows = {p: f"key:{i}" for i,p in enumerate(paths)}
    texts = {p: wire.patch(p) for p in paths}
    calls.clear()
    with wire.api_server() as server:
        process=wire.Process(Path(sys.argv[1]), f"http://127.0.0.1:{server.server_port}")
        try:
            def show(p):
                process.send({"type":"render","surface":"document","view":"diff","session_dir":"/session","argument":p+" · diff"})
                receive(process,p)
            for p in paths: show(p)
            assert calls == ["status",*paths], calls
            for step in range(1,9):
                calls.clear()
                seen = []
                for i,p in enumerate(paths):
                    if step==1 or (i+step)%3==1: continue
                    replacement = {2:None,3:"",4:"v4",5:"V4",6:None,7:"Ω",8:""}.get(step)
                    if replacement is not None and replacement == rows[p]: continue
                    rows[p]=replacement
                    texts[p]=wire.patch(p)+f"+{step}\n"
                # Begin with the path the single mounted document currently holds.
                process.action("diff","refresh",None,sequence=step)
                receive(process,paths[-1])
                for p in paths[:-1]: show(p)
                # Restore the original endpoint for the next status refresh.
                if n>1: show(paths[-1])
                print(json.dumps({"n":n,"step":step,"calls":calls},ensure_ascii=False))
                assert calls.count("status")==1,calls
                assert all(calls.count(p)<=1 for p in paths),calls
                if step==1: assert calls==["status"],calls
            process.send({"type":"close","view":"diff"})
            assert not wire.WRITES, wire.WRITES
        finally:
            process.close()
