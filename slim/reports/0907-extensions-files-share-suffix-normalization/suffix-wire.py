#!/usr/bin/env python3
"""Files worker's tree and document code profiles, with a local read-only API."""
import hashlib
import http.server
import importlib.util
import json
from pathlib import Path
import sys
import threading
import urllib.parse

fixture, executable = map(lambda part: str(Path(part).resolve()), sys.argv[1:])
spec = importlib.util.spec_from_file_location("files_fixture", fixture)
files = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(files)

session = files.A[1]
# Basename, catalogue icon and the document's language. None means the
# symlink icon is tested without asking the workspace to open its target.
cases = [
    ("main.rs","file-code","rust"),
    ("Mixed.RS","file-code","rust"),
    ("script.BaSh","file-terminal","bash"),
    ("guess.İS","file","text"),
    ("Cargo.lock","file-lock","toml"),
    ("Dockerfile","container","bash"),
    ("Pipfile","file","toml"),
    (".rs","file-code","text"),
    (".md","file-text","text"),
    (".notes.Md","file-text","text/markdown"),
    (".env.json","file-braces","json"),
    ("package-lock.json","file-lock","json"),
    ("pnpm-lock.yaml","file-lock","yaml"),
    ("compose.prod.YmL","container","yaml"),
    ("compose.ＹＭＬ","file","text"),
    ("notes.marKdown","file-text","text/markdown"),
    ("note.ｍｄ","file","text"),
    ("notes.md.","file","text"),
    ("map.KEY","file-key","text"),
    ("code.KT","file-code","text"),
    ("table.TsV","file-spreadsheet","text"),
    ("x.JSONL","file-braces","json"),
    ("текст.𝖒𝖉","file","text"),
    ("link.RS","file-symlink",None),
    ("img.PNG","file-image","text"),
    ("section.jsx","file-code","javascript"),
]
sources = {name: f"fixture: {name} — 🧪\n" for name,_,language in cases if language}
reads = []
errors = []

class Reader(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        query = dict(urllib.parse.parse_qsl(url.query, keep_blank_values=True))
        assert self.headers.get("Authorization") == "Bearer fixture" and query.pop("session_dir") == session
        path = query.pop("path","")
        assert not query,query
        reads.append((url.path,path))
        if url.path=="/workspace/changes/paths":
            answer={"repository":False,"entries":[]}
        elif url.path=="/workspace/list" and not path:
            answer={"path":"","workspace_path":"/synthetic","entries":[
                {"name":name,"path":name,"kind":"file" if language else "symlink"}
                for name,_,language in cases]}
        elif url.path=="/workspace/file" and path in sources:
            answer={"path":path,"text":sources[path],"kind":"text"}
        else:
            errors.append((url.path,path))
            self.send_error(404)
            return
        body=files.encode(answer)
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        errors.append(("unexpected write", self.path))
        self.send_error(403)

    def log_message(self,*_):
        pass

class Server(http.server.ThreadingHTTPServer):
    daemon_threads=True

with Server(("127.0.0.1",0), Reader) as server:
    thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.02},daemon=True)
    thread.start()
    worker=files.Worker(executable,f"http://127.0.0.1:{server.server_port}")
    try:
        worker.send("render",context=files.A[0],session_dir=session,surface="panel",view="tree")
        def tree_frame(frame):
            return any(node.get("type")=="tree" and len(node["rows"])==len(cases)+1
                       for node in files.children(frame["root"]))
        panel=worker.keep("panel","tree",tree_frame)
        tree=next(node for node in files.children(panel["root"]) if node.get("type")=="tree")
        rows={row["id"]:row for row in tree["rows"]}
        assert all(rows[name]["icon"]==icon for name,icon,_ in cases), [(n,w,rows[n]["icon"]) for n,w,_ in cases if rows[n]["icon"]!=w]
        worker.send("close",view="tree")
        for i,(name,_,language) in enumerate(cases):
            if not language:
                continue
            widget, field = ("content","source") if language=="text/markdown" else ("code","text")
            worker.render(f"doc-{i}",files.A,name)
            def loaded(frame):
                return any(node.get("type")==widget and node.get(field)==sources[name]
                           for node in files.children(frame["root"]))
            document=worker.keep("document",f"doc-{i}",loaded)
            body=next(node for node in files.children(document["root"]) if node.get("type")==widget)
            assert body["language"]==language, (name,language,body)
            worker.send("close",view=f"doc-{i}")
    finally:
        worker.finish()
        server.shutdown()
        thread.join(timeout=2)
assert not errors,errors
# Directory and status reads are separate and may arrive in either order
# on the two local handler threads. Document reads follow each prior reply.
before=sorted(reads[:2])
assert before==[("/workspace/changes/paths",""),("/workspace/list","")],reads
assert reads[2:]==[("/workspace/file",name) for name in sources],reads
wire=bytes(worker.trace)
routes=json.dumps(before+reads[2:],ensure_ascii=False,separators=(",",":")).encode()
print(len(cases),worker.frames,len(wire),hashlib.sha256(wire).hexdigest(),len(reads),hashlib.sha256(routes).hexdigest())
