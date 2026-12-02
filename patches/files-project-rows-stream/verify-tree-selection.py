"""Check that streaming preserves post-traversal selection for odd listings."""
import contextlib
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
        entries = []
        if folder == "":
            entries = [
                {"name":"src","path":"src","kind":"directory"},
                {"name":"ordinary.rs","path":"ordinary.rs","kind":"file"},
                {"name":"misplaced.rs","path":"src/misplaced.rs","kind":"file"},
            ]
        body = json.dumps({"path":folder,"entries":entries,
                           "truncated":False,"workspace_path":"/workspace"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

def run(package):
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),Api) as server:
        server.list_reads = []
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        with contextlib.ExitStack() as stack:
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            process = wire.Process(package, f"http://127.0.0.1:{server.server_port}")
            stack.callback(process.close)
            initial = process.render("panel")
            frames = [initial]
            for seq, (path, expected) in enumerate([("ordinary.rs", True), ("src/misplaced.rs", False)],1):
                process.action("panel","files",{"id":path,"event":"select"},sequence=seq)
                frame=process.wait(lambda m: m.get("view")=="panel" and m.get("sequence")==seq)
                rows=frame["root"]["children"][-1]["rows"]
                assert [row["id"] for row in rows]==[".","src","ordinary.rs","src/misplaced.rs"],rows
                assert next(row for row in rows if row["id"]==path)["selected"] is expected,rows
                frames.append(frame)
            assert server.list_reads==[("","/session"),("src","/session")]
            return frames,server.list_reads

old,new=[run(Path(arg).resolve()) for arg in sys.argv[1:]]
assert old==new
print("3 identical selection frames; same 2 directory reads")
