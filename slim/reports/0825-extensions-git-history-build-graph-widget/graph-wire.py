"""Scoped read-only Git graph projection trace with a loopback Core substitute."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import urllib.parse

package, fixture = [Path(x).resolve() for x in sys.argv[1:]]
spec=importlib.util.spec_from_file_location("stock_git_wire",fixture)
w=importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(w)

a,b,c,d,e,f=(ch*40 for ch in "abcdef")
head64="1"*64
labels={
    a:"Merge topic α", b:"искать λ first", c:"искать λ second", d:"Root",
    e:"Tail author", f:"", head64:"Other workspace head",
}
authors={a:"Demo Author",b:"Синтетический автор"}
wide=[format(i,"040x") for i in range(128,208)]
all_parents={a:[b,c,*wide],b:[d],c:[d],d:[e],e:[f],f:[],head64:[]}
refs={a:[{"kind":"head","name":"HEAD"},{"kind":"branch","name":"main"},
         {"kind":"remote","name":"origin/main"},{"kind":"tag","name":"готово"}]}
reads=[]

def log_entry(oid):
    return dict(hash=oid,short=oid[:7],summary=labels[oid],
                author=authors.get(oid,"Fixture"),
                email="12345+fixture@users.noreply.github.com" if oid==b else "fixture@example.invalid",
                parents=all_parents[oid],refs=refs.get(oid,[]),time=None if oid==f else 1700000000)

class GraphFixture(w.Api):
    def do_GET(self):
        assert self.headers.get("Authorization")=="Bearer fixture"
        parsed=urllib.parse.urlsplit(self.path)
        query=urllib.parse.parse_qs(parsed.query)
        session=query["session_dir"][0]
        path=parsed.path
        reads.append((session,path,query.get("skip"),query.get("hash")))
        assert session in {"/alpha","/beta","/empty"},(session,path)
        status=200
        if path=="/workspace/changes/refs":
            data={"refs_revision":session+"-revision"}
        elif path=="/workspace/log":
            assert query["all"]==["true"] and query["limit"]==["100"],query
            offset=int(query["skip"][0])
            if session=="/alpha":
                ids=([a,b,c,d] if offset==0 else [e,f])
                assert offset in (0,4),offset
            elif session=="/beta":
                assert offset==0,offset
                ids=[head64]
            else:
                assert offset==0,offset
                ids=[]
            data={"head":ids[0] if ids else None,"has_more":session=="/alpha" and not offset,
                  "entries":[log_entry(oid) for oid in ids]}
        elif path=="/workspace/commit":
            assert session=="/alpha" and query["hash"][0] in (b,c),query
            oid=query["hash"][0]
            if oid==c:
                status,data=403,{"error":"fixture inspector unavailable"}
            else:
                data={**log_entry(oid),"body":"synthetic inspector body","files":[],
                      "files_truncated":False,"patch":"","truncated":False}
        else:
            raise AssertionError((path,query))
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

w.Api=GraphFixture
frames=[]
with tempfile.TemporaryDirectory(prefix="scoped-git-graph-") as temp, w.api_server() as server:
    w.TEST_WIRE=Path(temp)
    process=w.Process(package,f"http://127.0.0.1:{server.server_port}")
    def mount(context,view):
        process.send({"type":"context","context":context,"session_dir":"/"+context,
                      "workspace":"/synthetic/"+context})
        redraw(context,view)
    def redraw(context,view):
        process.send({"type":"render","context":context,"view":view,"session_dir":"/"+context,
                      "surface":"document","argument":"Граф коммитов"})
    def nodes(msg):
        return tuple(w.walk(msg.get("root",{})))
    def lanes(msg):
        return next((x for x in nodes(msg) if x.get("type")=="lanes"),{})
    def record(view,ids,selected=None,inspector=None):
        def ready(message):
            if message.get("view")!=view or message.get("type")!="view":
                return False
            if ids==[]:
                return any(node.get("text")=="Коммитов нет" for node in nodes(message))
            parts=lanes(message)
            rows=parts.get("rows",[])
            if [row["id"] for row in rows]!=ids:
                return False
            if [row["id"] for row in rows if row["selected"]]!=([] if selected is None else [selected]):
                return False
            return inspector is None or any(inspector in str(node.get("text","")) for node in nodes(message))
        frame=process.wait(ready)
        assert frame["title"]=="Commit Graph",frame
        if ids:
            root=lanes(frame)
            assert (root["id"],root["action"])==("graph","graph_log"),root
            assert [(x["label"],x["kind"],x["weight"]) for x in root["columns"]]==[
                ("Graph","graph",30),("Description","text",37),("Date","text",13),
                ("Author","person",11),("Commit","mono",9)]
            for row,oid in zip(root["rows"],ids):
                assert all(seg["from"] <= 63 and seg["to"] <=63 for side in ("up","down") for seg in row[side])
                assert row["label"]==(labels[oid] or "(без описания)"),row
                assert row["cells"][4]==oid[:7],row
                assert [(choice["action"],choice["value"]) for choice in row["menu"]]==[
                    ("open_commit",oid),("keep_commit",oid),("copy",oid)]
                assert not any("@users.noreply.github.com" in str(v) for v in row.values()),row
            first=root["rows"][0]
            if ids[0]==a:
                assert any(63 in (seg["from"],seg["to"]) for seg in first["down"]),first
                assert [x["tone"] for x in first["refs"]]==["accent","accent","muted","warning"],first
        frames.append(frame)
        return frame
    try:
        initial=[a,b,c,d]
        mount("alpha","ga")
        record("ga",initial)
        # Search changes the selected graph row and opens a read-only inspector.
        process.action("ga","graph_search","ИСКАТЬ λ",sequence=2)
        record("ga",initial,b,"synthetic inspector body")
        # A refused inspector must leave the addressed graph and selected row visible.
        process.action("ga","graph_next",None,sequence=3)
        record("ga",initial,c,"fixture inspector unavailable")
        process.action("ga","close_commit_details",None,sequence=4)
        record("ga",initial)
        process.action("ga","graph_more",None,sequence=5)
        record("ga",initial+[e,f])
        process.action("ga","graph_more",None,sequence=6)
        record("ga",initial+[e,f])
        mount("beta","gb")
        record("gb",[head64])
        mount("empty","ge")
        record("ge",[])
        redraw("alpha","ga")
        record("ga",initial+[e,f])
    finally:
        process.close()
    assert not w.WRITES,w.WRITES
    assert not any(message["type"] in {"set_session","open_document"} for message in process.wire)
    assert reads==[
        ("/alpha","/workspace/changes/refs",None,None),
        ("/alpha","/workspace/log",["0"],None),
        ("/alpha","/workspace/commit",None,[b]),
        ("/alpha","/workspace/commit",None,[c]),
        ("/alpha","/workspace/log",["4"],None),
        ("/beta","/workspace/changes/refs",None,None),
        ("/beta","/workspace/log",["0"],None),
        ("/empty","/workspace/changes/refs",None,None),
        ("/empty","/workspace/log",["0"],None),
    ],reads
trace=json.dumps([frames,reads],ensure_ascii=False,separators=(",",":")).encode()
print(json.dumps(dict(frames=len(frames),reads=len(reads),bytes=len(trace),
                      sha256=hashlib.sha256(trace).hexdigest()),sort_keys=True))
