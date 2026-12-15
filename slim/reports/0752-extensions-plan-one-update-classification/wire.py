"""Plan status matrix through real stdio, with synthetic tool-state HTTP history."""
import argparse
import hashlib
import http.server
import itertools
import json
from pathlib import Path
import subprocess
import threading
import urllib.parse

TOOL = "update_plan"
NA = object()
SESSION = "/fixture/plan"
FLAGS = [
    "surfaces.page.embedded.v1", "surfaces.preview.v1", "session.entries.tools.v1",
    "session.tool_state.v1", "manifest.dependencies.tools.v1", "surfaces.badge.visibility.v1",
    "widgets.setting_row.v1", "widgets.setting_row.reset.v1", "preferences.visual.v1",
]
STATUSES = [
    "done", "running", "failed", "denied", "interrupted", "completed", "success",
    " future ", "Другое", "", None, False, 7, {"new": True}, NA,
]
NAMES = [TOOL, "update_plan ", "other_tool", NA]
PLANS = [
    ("bare", [("old","pending"),("done","completed")], NA),
    ("null", [("fallback","pending")], None),
    ("explicit", [("shadow","pending")], {"plan":[{"step":"edited","status":"pending"}]}),
    ("encoded", [("shadow","pending")], '{"plan":[{"step":"encoded","status":"completed"}]}'),
    ("empty", [("shadow","pending")], {"plan":[]}),
    ("malformed", [("shadow","pending")], "{bad"),
    ("scalar", [("shadow","pending")], False),
    ("completed", [("finished","completed")], NA),
    ("unknown-step", [("future step","new")], NA),
]

def raw(message):
    return json.dumps(message, ensure_ascii=False, separators=(",",":")).encode()+b"\n"

def entry(name, status, original, effective):
    tool={"call_id":"fixture","args":{"plan":[{"step":a,"status":b} for a,b in original]}}
    for key,value in [("name",name),("status",status),("effective_args",effective)]:
        if value is not NA:
            tool[key]=value
    return {"role":"assistant","tool":tool}

def decoded(original, effective):
    if effective is NA or effective is None:
        return original
    if isinstance(effective,str):
        try:
            effective=json.loads(effective)
        except ValueError:
            return []
    if not isinstance(effective,dict) or not isinstance(effective.get("plan"),list):
        return []
    return [(row["step"],row["status"]) for row in effective["plan"]]

def snapshot(active, entries):
    return {"type":"session_snapshot","context":"fixture","session_dir":SESSION,
            "state":{"execution":{"active":active}},"entries":entries}

def setup(mode, origin=None):
    hello={"type":"hello","protocol":1,"features":FLAGS,"workspace":"/fixture"}
    if origin:
        hello["server"]={"origin":origin,"token":"fixture"}
    return [hello, {"type":"context","context":"fixture","session_dir":SESSION,
                    "window_visual":{"revision":1,"preferences":{"visibility":mode}}},
            snapshot(None,[]),
            *[{"type":"render","context":"fixture","session_dir":SESSION,
               "view":name,"surface":name} for name in ("badge","popup")]]

def comparable(binary, packets, expected):
    proc=subprocess.run([binary],input=b"".join(raw(p) for p in packets),
                        capture_output=True,timeout=35)
    assert proc.returncode==0 and not proc.stderr, proc.stderr
    lines=proc.stdout.splitlines()
    assert len(lines)==2*len(expected),(len(lines),len(expected))
    signatures=[]
    for i,(label,want) in enumerate(expected):
        frames=[json.loads(x) for x in lines[i*2:i*2+2]]
        assert {(f.get("view"),f.get("type")) for f in frames}=={
            ("badge","badge"),("popup","view")}, (label,frames)
        by_name={f.get("view"):f for f in frames}
        badge=by_name["badge"]
        popup=by_name["popup"]
        assert all(v.get("session_dir")==SESSION for v in frames),(label,frames)
        if isinstance(want,str):
            assert badge["title"]=="План недоступен" and not badge["hidden"],(label,badge)
            assert any(want in x for x in badge["lines"]),(label,badge,want)
            buttons=[x.get("action") for x in popup["root"]["children"]]
            assert "retry_plan" in buttons,(label,popup)
        else:
            hidden=not want
            assert badge["hidden"]==hidden,(label,badge,want)
            title="План" if hidden else f"План {sum(s=='completed' for _,s in want)}/{len(want)}"
            assert badge["title"]==title and badge["lines"]==[],(label,badge,title)
            steps=[row["children"][1]["text"] for row in popup["root"]["children"]]
            assert steps==[text for text,_ in want],(label,steps,want)
        signatures.append(str(label))
    return {"cases":len(expected),"frames":len(lines),"bytes":len(proc.stdout),
            "sha256":hashlib.sha256(proc.stdout).hexdigest(),
            "case_labels_sha":hashlib.sha256(raw(signatures)).hexdigest()}

def current(binary):
    packets=setup("current")
    prior=[("earlier","pending")]
    expected=[("blank",[])]
    for name,status,(kind,original,effective),active,barrier in itertools.product(
            NAMES,STATUSES,PLANS,[None,{},False],[False,True]):
        entries=[entry(TOOL,"done",prior,None)]
        if barrier:
            entries.append({"role":"user"})
        entries.append(entry(name,status,original,effective))
        show = name==TOOL and (status=="done" or (status=="running" and active is not None))
        visible=decoded(original,effective) if show else [] if barrier else prior
        if active is None and all(s=="completed" for _,s in visible):
            visible=[]
        packets.append(snapshot(active,entries))
        expected.append(((str(name).replace(str(NA),"absent"),str(status).replace(str(NA),"absent"),
                          kind,active,barrier),visible))
    return comparable(binary,packets,expected)

class History(http.server.ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,replies):
        self.replies=iter(replies)
        self.reads=[]
        self.errors=[]
        super().__init__(("127.0.0.1",0),Handler)

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        uri=urllib.parse.urlsplit(self.path)
        query=urllib.parse.parse_qs(uri.query)
        if (uri.path!="/history/tool-state" or
            query!={"name":[TOOL],"session_dir":[SESSION]} or
            self.headers.get("Authorization")!="Bearer fixture"):
            self.server.errors.append(self.path)
            self.send_error(403)
            return
        self.server.reads.append((uri.path,SESSION,TOOL))
        status,body=next(self.server.replies,(500,{"error":"unexpected history read"}))
        data=raw(body)
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_POST(self):
        self.server.errors.append(("unexpected write",self.path))
        self.send_error(403)
    def log_message(self,*_):
        pass

def historical(binary):
    replies=[(200,{"revision":"fixture","tool":None})]
    expected=[("blank",[])]
    for name,status,(kind,original,effective) in itertools.product(
            [TOOL,"other_tool"],STATUSES,[p for p in PLANS if p[2] is not NA]):
        tool=entry(name,status,original,effective)["tool"]
        replies.append((200,{"revision":"fixture","tool":tool}))
        if name!=TOOL or not isinstance(status,str):
            want="неверный ответ для инструмента"
        elif status!="done":
            want="Сохранённое обновление плана не подтверждено."
        else:
            want=decoded(original,effective)
        expected.append(((name,str(status).replace(str(NA),"absent"),kind),want))
    replies.append((409,{"error":"fixture not ready"}))
    expected.append(("not-ready","История чата ещё не готова."))
    server=History(replies)
    thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.02},daemon=True)
    thread.start()
    try:
        packets=setup("always",f"http://127.0.0.1:{server.server_port}")
        packets.extend(snapshot(None,[entry(TOOL,"done",[("resident, not history","pending")],None)])
                       for _ in expected[1:])
        result=comparable(binary,packets,expected)
        assert len(server.reads)==len(replies) and not server.errors,(len(server.reads),len(replies),server.errors)
        result["http_reads"]=len(server.reads)
        result["route_sha"]=hashlib.sha256(raw(server.reads)).hexdigest()
        return result
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("binary",type=lambda p:Path(p).resolve())
    args=ap.parse_args()
    print(json.dumps({"current":current(args.binary),"always":historical(args.binary)},sort_keys=True))

if __name__=="__main__":
    main()
