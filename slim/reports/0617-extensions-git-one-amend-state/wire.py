import json, subprocess, threading, http.server, sys, time, queue, tempfile, pathlib,os
from urllib.parse import urlsplit
oid='abc1234'+'0'*33
def status():
    return {"repository": True, "refs_revision":"a", "branch":"main","head":{"short":"abc1234","hash":oid, "summary":"Subject"},"upstream":None,"ahead":0,"behind":0,"truncated":False,"entries":[{"path":"src/test.rs","status":"modified","staged":"modified","unstaged":None,"added":1,"deleted":2}]}
def reply(path):
    if path=='/workspace/commit':
        return {"hash":oid,"short":"abc1234","summary":"Subject","body":"Body","patch":"","parents":["0123456"],"changes":status(),"commit":{"short":"abc1234","summary":"Subject"}}
    if path=='/workspace/log':return {"head":oid,"has_more":False,"entries":[{"hash":oid,"short":"abc1234","parents":["0123456"],"summary":"Subject","author":"Tester","time":0,"refs":[]}]}
    if path=='/workspace/branches': return {"current":"main","branches":[{"name":"main"}]}
    return status()
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path=urlsplit(self.path).path
        inp=self.rfile.read(int(self.headers.get("content-length",0)))
        calls.append((self.command,self.path,inp.decode()))
        if self.command=='POST' and path=='/workspace/commit':
            paused.set(); assert go.wait(timeout=4)
        res=reply(path)
        if self.command=="POST":
            res["changes"]["entries"][0]["path"]="src/confirmed.rs"
        data=json.dumps(res).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    do_POST=do_GET
    def log_message(self,*a):pass
def walk(o):
    if isinstance(o,dict):
        if o.get("type")=="panel_editor": yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o,list):
        for v in o: yield from walk(v)
def run(binary,kind,port):
    global calls,go,paused
    calls=[]; go=threading.Event();paused=threading.Event()
    frames=[]
    with tempfile.TemporaryDirectory() as tmp:
        p=subprocess.Popen([str(pathlib.Path(binary).resolve())],stdout=subprocess.PIPE,stdin=subprocess.PIPE,
                           stderr=subprocess.PIPE,cwd=tmp,env={**os.environ,"XDG_CONFIG_HOME":tmp})
        q=queue.Queue()
        def receive():
            for line in p.stdout:q.put(line)
        threading.Thread(target=receive,daemon=True).start()
        def send(**m):
            p.stdin.write(json.dumps(m).encode()+b"\n");p.stdin.flush()
        def editor(seq,expected,amend):
            until=time.monotonic()+3
            seen=[]
            while time.monotonic()<until:
                try:line=q.get(timeout=0.25)
                except queue.Empty:continue
                msg=json.loads(line)
                assert msg.get("type")=="view",str(msg)[:180]
                assert msg["view"]=="p" and msg.get("session_dir")=="/s"
                if msg.get("sequence",0)!=seq:continue
                editors=list(walk(msg))
                if not editors: continue
                e,=editors
                field,bar=e["children"]
                action=bar["children"][-1]
                am=action["menu"][0]["checked"]
                seen.append((field["value"],am))
                if field["value"]==expected and am==amend and not action["disabled"]:
                    frames.append((seq,e)); return
            raise AssertionError((kind,seq,expected,amend,seen[-4:]))
        ctx=dict(context="c",session_dir="/s")
        def act(seq,action,value,expected,amend):
            send(type="action",action=action,value=value,view="p",sequence=seq,**ctx)
            editor(seq,expected,amend)
        try:
            send(type="hello",protocol=1,workspace="/mock",features=["surfaces.panel.visibility.v1","widgets.controls.v1"],
                 server={"origin":"http://127.0.0.1:"+str(port),"token":"fixture"})
            send(type="context",workspace="/mock",**ctx)
            send(type="render",surface="panel",view="p",**ctx)
            editor(0,"",False)
            act(1,"amend",None,"Subject\n\nBody",True)
            act(2,"message","Check","Check",True)
            act(3,"commit","Check","Check",True)
            assert paused.wait(timeout=2)
            if kind==0:act(4,"message","Check","Check",True)
            if kind==1:act(4,"message","Other","Other",True)
            if kind==2:act(4,"amend",None,"Check",False)
            if kind==3:
                act(4,"message","Other","Other",True)
                act(5,"message","Check","Check",True)
            go.set()
            until=time.monotonic()+2
            while True:
                if time.monotonic()>until:raise AssertionError('post-commit refresh missing')
                try:line=q.get(timeout=0.25)
                except queue.Empty: continue
                if b"confirmed.rs" in line: break
            expected,amend=[("",False),("Other",True),("Check",False),("Check",True)][kind]
            act(6,"signoff",None,expected,amend)
            send(type="close",view="p",**ctx)
            send(type="render",surface="panel",view="p",**ctx)
            editor(0,expected,amend)
            post,=[c for c in calls if c[0]=="POST"]
            assert json.loads(post[2])==dict(session_dir="/s",message="Check",amend=True,signoff=False,no_verify=False,all_tracked=False)
            return [frames,post]
        finally:
            go.set();p.stdin.close()
            try:p.wait(timeout=2)
            except subprocess.TimeoutExpired:p.kill();p.wait()
            assert p.returncode==0 and not p.stderr.read()
if __name__=='__main__':
    import hashlib
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        expect=None
        for binary in sys.argv[1:]:
            result=[run(binary,k,server.server_port) for k in range(4)]
            encoded=json.dumps(result,ensure_ascii=False,separators=(',',':')).encode()
            print(binary,len(result),sum(len(e) for e,_ in result),len(encoded),hashlib.sha256(encoded).hexdigest(),flush=True)
            if expect is not None:assert encoded==expect
            expect=encoded
        server.shutdown()
