"""Run a native SDK caller against a strict loopback-only Core substitute."""
import hashlib
import http.server
import json
from pathlib import Path
import subprocess
import sys
import threading

SA = "session_dir=%2Factive%20%26%20%D0%B6"
R = "raw\tстрока 🧪\n"
BAD = "not-json"
V = {"label":"запись\r\n","parts":[None,42]}

# Method, exact URI, optional POST body, inspector header, status, raw reply.
post = ("POST", f"/post?{SA}", V, None, 200, '{"accepted":true}')
fixtures = [
    ("GET", f"/active?q=space%20%2B%20%26&repeat=a&repeat=b&{SA}", None, None, 200, '{"answer":["✓",null,42]}'),
    ("GET", "/other?q=%C3%A9&session_dir=%2Fexplicit", None, None, 200, '"Other"'),
    ("GET", "/global", None, None, 200, "null"),
    ("GET", f"/raw?{SA}", None, None, 200, R),
    ("GET", f"/empty?{SA}", None, None, 204, ""),
    ("GET", f"/empty?{SA}", None, None, 204, ""),
    ("GET", f"/malformed?{SA}", None, None, 200, BAD),
    ("GET", f"/malformed?{SA}", None, None, 200, BAD),
    post, post,
    ("GET", f"/denied?{SA}", None, None, 409, '{"error":"mock denial λ"}'),
    ("GET", f"/denied?{SA}", None, None, 409, '{"error":"mock denial λ"}'),
    ("GET", f"/plain-denied?{SA}", None, None, 503, "unavailable"),
    ("GET", f"/workspace/commit?hash=aaaaaaa&{SA}", None, "inspector-v1", 200, '{"commit_summary":{"hash":"aaaaaaa"}}'),
    ("GET", f"/deferred?{SA}", None, None, 200, '["captured","✓"]'),
    ("GET", f"/denied?{SA}", None, None, 409, '{"error":"mock denial λ"}'),
    ("GET", f"/malformed?{SA}", None, None, 200, BAD),
]
records = []

class Reply(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.emit()

    def do_POST(self):
        self.emit()

    def emit(self):
        method, target, expected, inspector, status, content = fixtures[len(records)]
        data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        assert (method, target)==(self.command,self.path)
        assert self.headers.get("Authorization")=="Bearer fixture"
        assert self.headers.get("X-Proteus-Commit-View")==inspector
        if expected is None:
            assert not data and self.headers.get("Content-Type") is None
        else:
            assert self.headers.get("Content-Type")=="application/json"
            assert json.loads(data)==expected
        records.append((method,target,inspector,data.decode("utf-8")))
        reply=content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Length",str(len(reply)))
        self.send_header("Connection","close")
        self.end_headers()
        self.wfile.write(reply)

    def log_message(self, *args):
        pass

with http.server.HTTPServer(("127.0.0.1",0), Reply) as server:
    thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.025},daemon=True)
    thread.start()
    try:
        exe=Path(sys.argv[1]).resolve()
        run=subprocess.run([exe,f"http://127.0.0.1:{server.server_address[1]}"],timeout=30,
                           check=True,capture_output=True)
    finally:
        server.shutdown()
        thread.join()
    assert not run.stderr,run.stderr
assert len(records)==len(fixtures),records
decoded=dict(json.loads(line) for line in run.stdout.splitlines())
assert len(decoded)==19
for key, value in {
    "active":{"answer":["✓",None,42]},"other":"Other","global":None,"raw":R,"raw-empty":"",
    "raw-malformed":BAD,"default-post":{"accepted":True},"timed-post":{"accepted":True},
    "inspector":{"commit_summary":{"hash":"aaaaaaa"}},"deferred":["captured","✓"],
}.items():
    assert decoded[key]=={"ok":value},(key,decoded[key])
for key in ("denied","raw-denied","deferred-denied"):
    assert decoded[key]=={"status":409,"message":"mock denial λ"}
assert decoded["plain-denied"]=={"status":503,"message":"HTTP 503"}
for key in ("malformed","deferred-malformed"):
    assert decoded[key]=={"status":None,"message":"expected ident at line 1 column 2"},decoded[key]
assert decoded["json-empty"]=={"status":None,"message":"EOF while parsing a value at line 1 column 0"}
for key in ("offline-raw","offline-json"):
    assert decoded[key]=={"status":None,"message":"сервер ещё не подключён"}
transport=json.dumps(records,ensure_ascii=False,separators=(",",":")).encode()
print(json.dumps(dict(cases=len(decoded),requests=len(records),bytes=len(run.stdout),
                      result_sha256=hashlib.sha256(run.stdout).hexdigest(),
                      requests_sha256=hashlib.sha256(transport).hexdigest()),sort_keys=True))
