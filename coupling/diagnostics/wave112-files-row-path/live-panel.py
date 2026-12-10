from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import select
import subprocess
import threading
import time
from urllib.parse import urlsplit

CWD="/synthetic/workspace/Проект/"
DATA=[
    {"name":"README.md","path":"README.md","kind":"file"},
    {"name":"人.txt","path":"人.txt","kind":"file"},
    {"name":"tool.rs","path":"tool.rs","kind":"symlink"},
]
class Synthetic(BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self):
        route=urlsplit(self.path).path
        if route=="/workspace/list": payload={"workspace_path":CWD,"entries":DATA,"truncated":False}
        elif route in ("/workspace/changes/paths","/workspace/changes"): payload={"repository":False,"entries":[]}
        else:
            raise AssertionError(route)
        data=json.dumps(payload,ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

def run(variant,origin):
    p=subprocess.Popen([f"{variant}/files"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        for cmd in [
            {"type":"hello","protocol":4,"server":{"origin":origin,"token":"synthetic"}},
            {"type":"render","context":"native","view":"panel","surface":"panel","session_dir":"/synthetic/session"},
        ]:
            p.stdin.write((json.dumps(cmd)+"\n").encode())
        p.stdin.flush()
        deadline=time.monotonic()+8
        trace=b""
        while time.monotonic()<deadline:
            if not select.select([p.stdout],[],[], max(0,deadline-time.monotonic()))[0]:
                break
            ready=os.read(p.stdout.fileno(),131_072)
            if not ready:
                break
            trace+=ready
            while b"\n" in trace:
                line,trace=trace.split(b"\n",1)
                doc=json.loads(line)
                if doc.get("view")!="panel":
                    continue
                for tree in doc["root"].get("children",[]):
                    if tree.get("type")!="tree":
                        continue
                    rows=tree["rows"]
                    found={r["id"]:r for r in rows}
                    if "README.md" not in found:
                        continue
                    for item in DATA:
                        row=found[item["path"]]
                        expected=CWD+item["path"]
                        assert row["hint"]==expected, (variant,row)
                        assert row["menu"][2]["value"]==expected, (variant,row)
                        assert row["menu"][2]["action"]=="copy"
                    Path(variant,"panel-wire.json").write_bytes(line+b"\n")
                    return
        raise AssertionError((variant,trace))
    finally:
        p.stdin.close()
        p.stdin=None
        try:
            _,stderr=p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            raise
        assert p.returncode==0,(variant,stderr)

with ThreadingHTTPServer(("127.0.0.1",0),Synthetic) as server:
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        origin=f"http://127.0.0.1:{server.server_address[1]}"
        for v in ("before","after","stack-before","stack-after"): run(v,origin)
    finally:
        server.shutdown()
        thread.join()
for a,b in [("before","after"),("stack-before","stack-after")]:
    assert Path(a,"panel-wire.json").read_bytes()==Path(b,"panel-wire.json").read_bytes(),(a,b)
