import ctypes, json, os, selectors, signal, subprocess, sys, time

if ctypes.CDLL(None,use_errno=True).prctl(36,1,0,0,0)!=0:
    raise OSError(ctypes.get_errno(),"PR_SET_CHILD_SUBREAPER")
from pathlib import Path
SOURCE = {kind: Path(path).read_text() for kind,path in zip(
    ("before","after","tool","component_runtime","search_contract"),sys.argv[1:6])}
ENTRY=r'''
import json,os,signal,subprocess,sys,tempfile,threading,types
data=json.loads(sys.argv[1])
for name in ("component_runtime","search_contract","backend"):
    m=types.ModuleType(name); sys.modules[name]=m
    exec(compile(data[name],name+".py","exec"),m.__dict__)
backend=sys.modules["backend"]
REAL=subprocess.Popen
last=None
class TestPopen(REAL):
    def __init__(self,args,**kwargs):
        global last
        assert args[0]=="fixture-tgrep"
        query=args[-2]
        if query=="test-timeout-thread":
            code="import time;time.sleep(8)"
        else:
            assert query=="ordinary"
            row={"type":"match","data":{"path":{"text":"./fixture.txt"},"lines":{"text":"normal row\n"},"line_number":2}}
            code=f"print({json.dumps(row)!r},flush=True)"
        super().__init__([sys.executable,"-B","-c",code],**kwargs)
        last=self
        print("fixture-child="+str(self.pid),file=sys.stderr,flush=True)
RealTimer=threading.Timer
count=0
class TestTimer(RealTimer):
    def start(self):
        global count
        count+=1
        if count==1:
            raise RuntimeError("can't start new thread")
        return super().start()
subprocess.Popen=TestPopen
threading.Timer=TestTimer
tempfile.TemporaryFile=lambda *a,**kw: os.fdopen(os.memfd_create("fixture-tgrep-stderr",os.MFD_CLOEXEC),**kw)
filename="/fixture/examples/modules/tgrep-search/tool.py"
local={"__name__":"tgrep_fixture","__file__":filename}
exec(compile(data["tool"],filename,"exec"),local)
invoke0=local["invoke"]
def inspect(context,method,params):
    try:
        return invoke0(context,method,params)
    finally:
        if method=="invoke":
            print(f"fixture-active={len(backend._active)},closed={last.stdout.closed}",file=sys.stderr,flush=True)
local["invoke"]=inspect
raise SystemExit(local["main"]())
'''
EXPORT={"slot":"tool","module_id":"tgrep_search"}

def run(variant):
    data=dict(SOURCE,backend=SOURCE[variant])
    p=subprocess.Popen([sys.executable,"-B","-c",ENTRY,json.dumps(data)],stdin=subprocess.PIPE,
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    buf={p.stdout:b"",p.stderr:b""}
    owned=[]
    def read(stream):
        deadline=time.monotonic()+3
        with selectors.DefaultSelector() as reader:
            reader.register(stream,selectors.EVENT_READ)
            while b"\n" not in buf[stream]:
                if not reader.select(max(0,deadline-time.monotonic())):
                    raise TimeoutError("worker did not return fixture data")
                b=os.read(stream.fileno(),65536)
                if not b:
                    raise EOFError()
                buf[stream]+=b
        line,buf[stream]=buf[stream].split(b"\n",1)
        return line
    def send(frame):
        p.stdin.write((json.dumps(dict(jsonrpc="2.0",**frame))+"\n").encode()); p.stdin.flush()
    def invoke(i,query):
        callid=f"h:1:{i}"
        send({"id":callid,"method":"invoke","params":{
            "export":EXPORT,"lineage":{"root_invocation_id":callid,"parent_invocation_id":None,"depth":0},
            "params":{"call":{"id":f"fixture-{i}","name":"search","raw_arguments":None,
                              "surface":"function","args":{"query":query}},
                      "cwd":"/tmp","attribution":{"execution_id":"fixture","agent":None},
                      "skills":{"disabled":[]}}}})
    def child():
        marker=read(p.stderr)
        assert marker.startswith(b"fixture-child="),marker
        identifier=int(marker.split(b"=",1)[1]); owned.append(identifier)
        return identifier
    def exists(pid):
        return os.path.exists(f"/proc/{pid}")
    try:
        send({"id":"h:1:0","method":"initialize","params":{"protocol_version":"proteus.component/v1",
           "component_id":"fixture","exports":[{**EXPORT,"contract_version":"v1",
             "composition":"ordered_many","host_features":[],"module_config":{"binary":"fixture-tgrep"}}]}})
        assert json.loads(read(p.stdout))["result"]["exports"][0]["module_id"]=="tgrep_search"
        invoke(1,"test-timeout-thread")
        leaked=child()
        info=read(p.stderr)
        reply=json.loads(read(p.stdout))
        assert reply=={"jsonrpc":"2.0","id":"h:1:1","error":{
            "code":-32603,"message":"can't start new thread"}},reply
        assert info==(b"fixture-active=1,closed=False" if variant=="before" else b"fixture-active=0,closed=True")
        assert exists(leaked)==(variant=="before")
        invoke(2,"ordinary")
        healthy=child()
        info=read(p.stderr)
        reply=json.loads(read(p.stdout))["result"]["result"]
        assert reply["output"]=="fixture.txt:2: normal row" and reply["metadata"]["results"]==1
        assert info==(b"fixture-active=1,closed=True" if variant=="before" else b"fixture-active=0,closed=True")
        assert not exists(healthy)
        p.stdin.close()
        assert p.wait(timeout=2)==0 and not exists(leaked)
        assert not buf[p.stdout]+p.stdout.read()
        print(variant, "original failure + healthy sibling + EOF OK; failed child",
                       "alive until EOF" if variant=="before" else "reaped before reply",flush=True)
    finally:
        if p.poll() is None:
            p.kill(); p.wait(timeout=2)
        for pid in owned:
            try:
                ready, _ = os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                continue
            if ready == 0:
                # It is still our direct adopted child, so its ID is reserved.
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                os.waitpid(pid, 0)
        for stream in (p.stdin,p.stdout,p.stderr): stream.close()

for _ in range(3):
    for variant in ("before","after"):
        run(variant)

