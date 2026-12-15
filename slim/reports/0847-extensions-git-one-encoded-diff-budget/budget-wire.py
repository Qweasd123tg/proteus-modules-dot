"""Real Git worker: check escaped page boundaries and unchanged read-only routes."""
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import urllib.parse

package, fixture = [Path(x).resolve() for x in sys.argv[1:]]
spec = importlib.util.spec_from_file_location("stock_git_wire", fixture)
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)

MAX = 4 * 1024 * 1024
LARGE = "big λ.txt"
ACTUAL = "server/é λ.txt"
MISSING = "<missing>"
CASE = {}
RESPONSES = {}
READS = []
NODES = 0
TOTAL_SIZE = 0
DIGEST = hashlib.sha256()

def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()

def header(path, kind):
    return {"path": path, "status":"modified",
            "message":{"binary":"Двоичный файл",
                       "too_large":"Diff превышает предел 512 КБ",
                       "unavailable":"Diff недоступен"}.get(kind)}

def make_text(total, escaped=True):
    # One non-ASCII codepoint plus escapes, including NUL and CR/LF.
    pattern = "\x00\t\"\\λ\r\n" if escaped else "x"
    width = len(encode(pattern)) - 2
    full, tail = divmod(total,width)
    return pattern * full + "a" * tail

class Api(w.Api):
    def do_GET(self):
        assert self.headers.get("Authorization") == "Bearer fixture"
        parsed = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        assert query.get("session_dir") == ["/session"], query
        if parsed.path == "/workspace/changes":
            assert set(query)=={"session_dir"},query
            READS.append(("status",))
            status, data = 200, w.changes()
            data["entries"] = [
                {"path":name,"status":"modified","unstaged":"modified","revision":f"r{idx}"}
                for idx,name in enumerate(CASE)
            ]
        elif parsed.path == "/workspace/diff":
            qpath, = query["path"]
            READS.append(("diff",qpath))
            status, data = RESPONSES[qpath]
        else:
            raise AssertionError((parsed.path,query))
        content = data if isinstance(data,bytes) else encode(data)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

def expected(start):
    left = MAX
    files, parts = [], []
    for path, kind, content in list(CASE.values())[start:]:
        info = header(path,kind)
        charge = 32 + len(encode(info)) + len(encode(content if isinstance(content,str) and content!=MISSING else ""))
        if charge > left:
            break
        left -= charge
        files.append(info)
        if isinstance(content,str) and content!=MISSING:
            parts.append(content)
    text=""
    for part in parts:
        text += part
        if not text.endswith("\n"):
            text += "\n"
    return files,text

def record(process, phase, start):
    global NODES, TOTAL_SIZE
    files, patch = expected(start)
    def settled(msg):
        return (msg.get("view")=="budget" and msg["type"]=="view"
                and not any(str(n.get("text","")).startswith("Загружено ")
                            and " из " in n["text"] for n in w.walk(msg["root"]))
                and (any(n.get("type")=="diff" for n in w.walk(msg["root"]))
                     or any("превышает предел объёма" in str(n.get("text","")) for n in w.walk(msg["root"]))))
    frame = process.wait(settled)
    assert frame.get("session_dir")=="/session", frame.get("session_dir")
    children = tuple(w.walk(frame["root"]))
    diffs = [node for node in children if node["type"]=="diff"]
    if files:
        assert len(diffs)==1
        diff=diffs[0]
        assert diff["id"]==f"changes-{start}",diff["id"]
        assert diff["files"]==files,(phase,start,diff["files"],files)
        assert diff["patch"]==patch, (phase,start,len(diff["patch"]),len(patch))
    else:
        assert diffs==[], (phase,start)
    end = start + max(1,len(files))
    buttons=[n["value"] for n in children if n.get("action")=="changes_page"]
    assert [start,end] in buttons if end<len(CASE) else not any(a[1]>start for a in buttons),(phase,buttons)
    assert [start,0] in buttons if start else not any(a[1]<start for a in buttons),(phase,buttons)
    frame_bytes = encode(frame)
    NODES += 1
    TOTAL_SIZE += len(frame_bytes)
    DIGEST.update(encode([phase,start])+b"\n"+frame_bytes+b"\n")
    return end

w.Api = Api
third_charge = 32 + len(encode(header("empty\nλ", "binary"))) + 2
first_header = 32 + len(encode(header(ACTUAL,"text"))) + 2
with tempfile.TemporaryDirectory(prefix="git-budget-") as temp:
    w.TEST_WIRE=Path(temp)
    for phase, length, escaped, first_count in [
        ("second-at-limit-minus-one", MAX-first_header-third_charge-1, True, 2),
        ("second-exact-limit", MAX-first_header-third_charge, True, 2),
        ("second-limit-plus-one", MAX-first_header-third_charge+1, True, 1),
        ("first-limit-plus-one-escaped", MAX-first_header+1, True, 0),
        ("first-limit-plus-one-raw", MAX-first_header+1, False, 0),
    ]:
        CASE={
            LARGE:(ACTUAL,"text",make_text(length,escaped)),
            "empty\nλ":("empty\nλ","binary",MISSING),
            "non-string":("non-string","text",{"unexpected":["x",None]}),
            "null":("null","text",None),
            "empty":("empty","text",""),
            "failure":("failure","unavailable",MISSING),
            "tail":("tail","text","diff test ψ\n"),
        }
        # The HTTP thread serves already encoded bytes: generating a large
        # escaped fixture is not part of its response schedule.
        RESPONSES={}
        for index,(requested,(path,kind,patch)) in enumerate(CASE.items()):
            if kind=="unavailable":
                RESPONSES[requested]=(503,encode({"error":"synthetic failure"}))
            else:
                reply={"path":path,"kind":kind,"revision":f"r{index}"}
                if patch != MISSING:
                    reply["patch"]=patch
                RESPONSES[requested]=(200,encode(reply))
        assert len(expected(0)[0])==first_count
        READS.clear()
        with w.api_server() as server:
            worker=w.Process(package,f"http://127.0.0.1:{server.server_port}")
            try:
                worker.send({"type":"render","view":"prefill","surface":"document",
                             "session_dir":"/session","argument":LARGE+" · diff"})
                prefill=worker.wait(lambda f:f["type"]=="view" and f.get("view")=="prefill"
                                    and any(n.get("type")=="diff" for n in w.walk(f["root"])))
                preview, = [n for n in w.walk(prefill["root"]) if n.get("type")=="diff"]
                # A dedicated read avoids dependence on the worker completing a
                # big response while three speculative reads are also in flight.
                assert preview["patch"]==CASE[LARGE][2], (phase,"prefill",len(preview["patch"]))
                worker.send({"type":"render","view":"budget","surface":"document",
                             "session_dir":"/session","argument":"Все изменения"})
                nxt=record(worker,phase,0)
                worker.action("budget","changes_page",[0,nxt],sequence=17)
                record(worker,phase,nxt)
                worker.action("budget","changes_page",[nxt,0],sequence=18)
                record(worker,phase,0)
                worker.send({"type":"close","view":"budget"})
            finally:
                worker.close()
            counts = Counter(READS)
            assert counts[("status",)] == 1, counts
            assert {path for tag,*rest in READS if tag=="diff" for path in rest} == set(CASE), counts
            assert not w.WRITES and not any(frame["type"]!="view" for frame in worker.wire), (
                w.WRITES, [f["type"] for f in worker.wire])
            # Prefetch completion order is asynchronous; the endpoint/session/file
            # multiset, the selected frames and their file order are compared.
            DIGEST.update(encode(sorted(counts.items()))+b"\n")
assert NODES==15
print(NODES,TOTAL_SIZE,DIGEST.hexdigest())
