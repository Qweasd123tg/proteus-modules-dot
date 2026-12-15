"""Exact frames of two author surfaces from a native Git worker; loopback read-only Core substitute."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import urllib.parse

package, fixture = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
spec = importlib.util.spec_from_file_location("git_wire_fixture", fixture)
w = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(w)
os.environ["TZ"] = "UTC"
oid = "ab" * 20
short = oid[:7]
# Author, email, reported time, displayed date, expected avatar account, response mode.
cases = [
    ("Автор 🧪", "42+bot-name[bot]@USERS.NOREPLY.GITHUB.COM", 1700000000, "14.11 22:13", 42, "compact"),
    ("", "18446744073709551615+fixture@users.noreply.github.com", 0, "01.01 00:00", 2**64-1, "compact"),
    ("Legacy α", "fixture@users.noreply.github.com", None, "—", None, "legacy"),
    ("Custom user", "51+test@example.invalid", 1700000000, "14.11 22:13", None, "compact"),
    ("Malformed id", "042+test@users.noreply.github.com", "0", "—", None, "legacy"),
    ("Malformed name", "42+test--sep@users.noreply.github.com", False, "—", None, "compact"),
    ([], {}, None, "—", None, "compact"),
    ("Refused inspector", "fixture@example.invalid", 1700000000, "14.11 22:13", None, "refused"),
]
reads=[]
raw={}

class CaughtJson:
    def __getattr__(self, attr):
        return getattr(json, attr)

    def loads(self, string, *args, **kwargs):
        result=json.loads(string, *args, **kwargs)
        if isinstance(result, dict) and result.get("type")=="view":
            # Process reads text=True; UTF-8 payload is untouched and the line ending
            # is omitted from the comparison. JSON key order and escapes are kept.
            raw[id(result)]=string.rstrip("\n").encode("utf-8")
        return result

w.json=CaughtJson()

def log_row(index):
    author, email, at, *_=cases[index]
    return dict(hash=oid, short=short, summary=f"fixture {index}",
                author=author, email=email, time=at, parents=[], refs=[])

class Api(w.Api):
    def do_GET(self):
        assert self.headers.get("Authorization")=="Bearer fixture"
        url=urllib.parse.urlsplit(self.path)
        query=urllib.parse.parse_qs(url.query)
        session=query["session_dir"][0]
        index=int(session.removeprefix("/author-"))
        mode=cases[index][-1]
        path=url.path
        inspector=self.headers.get("X-Proteus-Commit-View")
        reads.append((session, path, query.get("hash"), inspector))
        status=200
        if path=="/workspace/changes/refs":
            assert not inspector
            data={"refs_revision":"revision"}
        elif path=="/workspace/log":
            assert not inspector and query["all"]==["true"] and query["limit"]==["100"]
            data={"head":oid,"has_more":False,"entries":[log_row(index)]}
        elif path=="/workspace/commit":
            assert query["hash"]==[oid]
            assert inspector in (None, "inspector-v1")
            data={**log_row(index),"body":"body","files":[],"files_truncated":False}
            if inspector and mode=="refused":
                status,data=403,{"error":"synthetic inspector denied"}
            elif inspector and mode=="compact":
                data={"commit_summary":data}
            else:
                data.update(patch="",truncated=False)
        else:
            raise AssertionError((path,query))
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

w.Api=Api
digest=hashlib.sha256()
outputs=0
size=0
with tempfile.TemporaryDirectory(prefix="git-author-") as directory, w.api_server() as server:
    w.TEST_WIRE=Path(directory)
    for index,(author,email,_,date,account,mode) in enumerate(cases):
        author=author if isinstance(author,str) else ""
        email=email if isinstance(email,str) else ""
        session=f"/author-{index}"
        base=len(reads)
        raw.clear()
        process=w.Process(package, f"http://127.0.0.1:{server.server_port}")
        def mount(view,argument):
            process.send({"type":"render","context":"author","view":view,
                          "session_dir":session,"surface":"document","argument":argument})
        def nodes(msg, kind):
            return [node for node in w.walk(msg.get("root",{})) if node.get("type")==kind]
        def record(frame):
            global outputs,size
            outputs+=1
            body=raw[id(frame)]+b"\n"
            size+=len(body)
            digest.update(body)
        try:
            process.send({"type":"context","context":"author","session_dir":session,
                          "workspace":"/synthetic"})
            mount("graph","Граф коммитов")
            process.wait(lambda m:m.get("view")=="graph" and nodes(m,"lanes"))
            process.action("graph","graph_log",{"id":oid,"event":"select"},sequence=2)
            def inspector_ready(msg):
                if msg.get("view")!="graph": return False
                if mode=="refused":
                    return any("synthetic inspector denied" in node.get("text","")
                               for node in nodes(msg,"text"))
                return bool(nodes(msg,"person"))
            inspector=process.wait(inspector_ready)
            expected={"type":"person","name":author,"detail":date}
            avatar={} if account is None else {"github_user_id":account}
            if mode=="refused":
                assert not nodes(inspector,"person"),inspector
            else:
                assert nodes(inspector,"person")==[expected|avatar],inspector
                mail=[node for node in nodes(inspector,"button") if node.get("icon")=="mail"]
                assert len(mail)==1 and mail[0]["label"]==email and mail[0]["value"]==email
            record(inspector)
            mount("diff", "Коммит "+oid)
            diff=process.wait(lambda m:m.get("view")=="diff" and nodes(m,"person"))
            assert diff["title"]=="Commit "+oid
            assert nodes(diff,"person")==[
                expected|{"detail":f"{email}  ·  {date}","inline":True}|avatar
            ],diff
            assert not any(node.get("icon")=="mail" for node in nodes(diff,"button")),diff
            record(diff)
        finally:
            process.close()
        expect=[(session,"/workspace/changes/refs",None,None),
                (session,"/workspace/log",None,None),
                (session,"/workspace/commit",[oid],"inspector-v1")]
        if mode!="legacy":
            expect.append((session,"/workspace/commit",[oid],None))
        assert reads[base:]==expect,reads[base:]
        assert not w.WRITES
        assert not any(frame["type"] in {"set_session","open_document"} for frame in process.wire)
http=json.dumps(reads,ensure_ascii=False,separators=(",",":")).encode()
print(json.dumps({"cases":len(cases),"frames":outputs,"frame_bytes":size,
                  "frame_sha256":digest.hexdigest(),"GETs":len(reads),
                  "GET_sha256":hashlib.sha256(http).hexdigest()},sort_keys=True))
