"""Exact Files POST envelopes through a real worker and a non-mutating mock."""
import hashlib
import importlib.util
import json
from pathlib import Path
import queue
import sys
import tempfile
import threading
import urllib.parse

package, fixture = [Path(arg).resolve() for arg in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("files_stock_fixture", fixture)
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
REGISTERED = {"/workspace/create","/workspace/rename","/workspace/delete",
              "/workspace/discard","/workspace/ignore"}
POSTS = []
PHASES = []
TICKETS = queue.Queue()
GATES = []
ERRORS = []

def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",",":")).encode()

class Gate:
    def __init__(self, route, query, raw):
        self.route,self.query,self.raw = route,query,raw
        self.ready = threading.Event()
        self.status,self.reply = 503,{"error":"unreleased fixture gate"}

    def release(self, status, reply):
        self.status,self.reply = status,reply
        self.ready.set()

class Api(w.Api):
    def do_POST(self):
        parsed = urllib.parse.urlsplit(self.path)
        body = self.rfile.read(int(self.headers["Content-Length"]))
        query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        if (parsed.path not in REGISTERED
            or self.headers.get("Authorization")!="Bearer fixture"
            or self.headers.get("Content-Type")!="application/json"):
            ERRORS.append((parsed.path,query))
            self.send_error(403)
            return
        gate=Gate(parsed.path,query,body)
        GATES.append(gate)
        TICKETS.put(gate)
        gate.ready.wait(timeout=7)
        payload=encode(gate.reply)
        self.send_response(gate.status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

def expect(action, session, endpoint, fields):
    gate = TICKETS.get(timeout=4)
    expected = encode({"session_dir":session, **fields})
    assert (gate.route,gate.query,gate.raw) == (endpoint,[("session_dir",session)],expected), (
        action,gate.route,gate.query,gate.raw,expected)
    POSTS.append((action,gate.route,gate.query,gate.raw.decode()))
    return gate

def quiet():
    try:
        gate = TICKETS.get(timeout=.05)
    except queue.Empty:
        return
    raise AssertionError(("unexpected duplicate or blocked write",gate.route,gate.raw))

def panel(worker, session, text=None, seq=None):
    def predicate(f):
        return (f.get("type")=="view" and f.get("view")=="panel"
                and f.get("session_dir")==session and (seq is None or f.get("sequence")==seq)
                and ((text is None and any(n.get("id")=="files" for n in w.walk(f["root"]))) or
                     (text is not None and any(text in str(n.get("text","")) for n in w.walk(f["root"])))))
    return worker.wait(predicate)

def mount(worker, session):
    worker.send({"type":"render","surface":"panel","view":"panel","session_dir":session})
    panel(worker,session)

def oppose(worker, label, action, value, endpoint, fields, seq, session="/session"):
    navigation = sum(f["type"] in ("open_document","retarget_document") for f in worker.wire)
    worker.action("panel",action,value,sequence=seq)
    gate = expect(label,session,endpoint,fields)
    message = f"mock refusal {label}"
    gate.release(409,{"error":message})
    frame = panel(worker,session,message)
    assert sum(f["type"] in ("open_document","retarget_document") for f in worker.wire)==navigation
    error, = [node["text"] for node in w.walk(frame["root"]) if message in str(node.get("text",""))]
    PHASES.append((label,session,error))

w.Api = Api
with tempfile.TemporaryDirectory(prefix="files-envelope-") as tmp, w.api_server() as server:
    w.TEST_WIRE=Path(tmp)
    worker = w.Process(package,f"http://127.0.0.1:{server.server_port}")
    try:
        mount(worker, "/session")
        worker.render("document")
        worker.action("panel","new-file",{"value":"src/lib","text":"пустой λ.rs"},sequence=2)
        gate=expect("new-file","/session","/workspace/create",
                    {"path":"src/lib/пустой λ.rs","kind":"file"})
        worker.action("panel","restore","sample.py",sequence=3)
        frame=panel(worker,"/session","Дождитесь завершения текущей операции",seq=3)
        error, = [n["text"] for n in w.walk(frame["root"])
                  if str(n.get("text","")).startswith("Дождитесь")]
        PHASES.append(("busy",frame["session_dir"],error))
        quiet()
        gate.release(200,{"ok":True})
        opened=worker.wait(lambda f:f["type"]=="open_document")
        assert opened["argument"]=="src/lib/пустой λ.rs" and opened["preview"] is False,opened
        PHASES.append(("new-file",opened))

        worker.action("panel","rename",{"value":"sample.py","text":"готово.py"},sequence=4)
        gate=expect("rename","/session","/workspace/rename",{"from":"sample.py","to":"готово.py"})
        gate.release(200,{"ok":True})
        retarget=worker.wait(lambda f:f["type"]=="retarget_document")
        assert retarget["from"]=="sample.py" and retarget["to"]=="готово.py",retarget
        PHASES.append(("rename",retarget))

        oppose(worker,"discard","restore",{"value":"sample.py"},"/workspace/discard",{"paths":["sample.py"]},5)
        oppose(worker,"ignore-default","ignore",["sample.py"],"/workspace/ignore",
               {"paths":["sample.py"],"target":"gitignore"},6)
        oppose(worker,"ignore-explicit","ignore",["sample.py","exclude"],"/workspace/ignore",
               {"paths":["sample.py"],"target":"exclude"},7)
        oppose(worker,"ignore-empty","ignore",["sample.py",""],"/workspace/ignore",
               {"paths":["sample.py"],"target":""},8)
        oppose(worker,"delete","delete","sample.py","/workspace/delete",{"paths":["sample.py"]},9)
        worker.action("panel","delete","",sequence=10)
        panel(worker,"/session",seq=10)
        quiet()

        mount(worker,"/other-session")
        oppose(worker,"new-folder","new-folder",{"value":"src/lib","text":"папка β"},"/workspace/create",
               {"path":"src/lib/папка β","kind":"directory"},11,session="/other-session")
        quiet()
    finally:
        for gate in GATES:
            gate.ready.set()
        worker.close()
assert not ERRORS and len(GATES)==len(POSTS)==8 and len(PHASES)==9,(ERRORS,POSTS,PHASES)
data=encode((POSTS,PHASES))
print(len(POSTS),len(PHASES),len(data),hashlib.sha256(data).hexdigest())
