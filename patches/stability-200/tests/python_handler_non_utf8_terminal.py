import json, os, selectors, subprocess, sys, time
from pathlib import Path
SOURCE = {variant: Path(path).read_text()
          for variant,path in zip(("before","after"),sys.argv[1:3])}
ENTRY=r'''
import json,os,sys,threading,types
source=sys.argv[1]
m=types.ModuleType("component_runtime")
sys.modules[m.__name__]=m
exec(compile(source,"component_runtime.py","exec"),m.__dict__)
if sys.argv[2]:
    (legacy_name,)=os.listdir(sys.argv[2])
else:
    legacy_name=os.fsdecode(b"legacy-\xff.txt")
assert os.fsencode(legacy_name)==b"legacy-\xff.txt"
def initialize(raw):
    values=m.require_initialize(raw)
    binding=m.require_initialize_export(values["exports"][0])
    return m.component_manifest(values["component_id"],[m.advertised_export(binding)])
def invoke(context,method,params):
    if method=="list-local-names":
        return {"ordinary":"русский " * 65536,"name":legacy_name}
    if method=="refused-local-path":
        raise m.ProtocolError(f"local path cannot be opened: {legacy_name}")
    if method=="cancelled-local-operation":
        ready=threading.Event()
        context.on_cancel(ready.set)
        print("fixture ready",file=sys.stderr,flush=True)
        if not ready.wait(2):
            raise RuntimeError("fixture did not cancel")
        raise m.InvocationCanceled(f"canceled while handling {legacy_name}")
    if method=="structural-error":
        return object()
    return ("Запись / 日本語 / 😀 " * 8192).strip()
m.run_component(initialize,invoke)
'''
EXPECT=("Запись / 日本語 / 😀 " * 8192).strip()
ROOT={"slot":"tool","module_id":"local-path-example"}
def run(kind, physical_directory=""):
    p=subprocess.Popen([sys.executable,"-B","-c",ENTRY,SOURCE[kind],physical_directory],
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    buffers={p.stdout:b"",p.stderr:b""}
    def send(value):
        p.stdin.write((json.dumps({"jsonrpc":"2.0",**value})+"\n").encode()); p.stdin.flush()
    def receive(stream):
        deadline=time.monotonic()+3
        with selectors.DefaultSelector() as readable:
            readable.register(stream,selectors.EVENT_READ)
            while b"\n" not in buffers[stream]:
                if not readable.select(max(0,deadline-time.monotonic())):
                    raise TimeoutError("RPC reply")
                chunk=os.read(stream.fileno(),65536)
                assert chunk
                buffers[stream]+=chunk
        line,buffers[stream]=buffers[stream].split(b"\n",1)
        return line
    def rpc():
        return json.loads(receive(p.stdout))
    def invoke(n,method):
        key=f"h:1:{n}"
        send({"id":key,"method":method,"params":{"export":ROOT,
              "lineage":{"root_invocation_id":key,"parent_invocation_id":None,"depth":0},"params":{}}})
        return key
    def expected_error(key,code):
        assert rpc()=={"jsonrpc":"2.0","id":key,"error":{
            "code":code,"message":"invocation response is not UTF-8 encodable"}}
    try:
        send({"id":"h:1:0","method":"initialize","params":{
            "protocol_version":"proteus.component/v1","component_id":"file-fixture",
            "exports":[{**ROOT,"contract_version":"v1","composition":"ordered_many",
                        "module_config":{},"host_features":[]}]}})
        assert rpc()["result"]["exports"][0]["module_id"]=="local-path-example"
        for n,method,code in ((1,"list-local-names",-32603),(3,"refused-local-path",-32602),
                              (5,"cancelled-local-operation",-32800)):
            id=invoke(n,method)
            if n==5:
                while receive(p.stderr)!=b"fixture ready":
                    pass
                send({"method":"$/cancelRequest","params":{"invocation_id":id,"cause":"user"}})
            if kind=="after":
                expected_error(id,code)
            valid=invoke(n+1,"unicode-text")
            assert rpc()=={"jsonrpc":"2.0","id":valid,"result":EXPECT}
        structural=invoke(7,"structural-error")
        assert rpc()=={"jsonrpc":"2.0","id":structural,"error":{
            "code":-32603,"message":"invocation returned a non-JSON result"}}
        with selectors.DefaultSelector() as ready:
            ready.register(p.stdout, selectors.EVENT_READ)
            assert not buffers[p.stdout] and not ready.select(0.05)
        p.stdin.close()
        assert p.wait(timeout=2)==0
        assert not buffers[p.stdout]+p.stdout.read()
        errors=buffers[p.stderr]+p.stderr.read()
        if kind=="before":
            assert b"UnicodeEncodeError" in errors,errors
        else:
            assert b"UnicodeEncodeError" not in errors,errors
        print(kind, "result, typed error, cancellation, good Unicode siblings and EOF verified")
    finally:
        if p.poll() is None:
            p.kill(); p.wait(timeout=2)
        for stream in (p.stdin,p.stdout,p.stderr):
            stream.close()

for n in range(3):
    for kind in ("before","after"):
        run(kind)

if len(sys.argv)>3 and sys.argv[3]=="--physical":
    import tempfile
    with tempfile.TemporaryDirectory(prefix="proteus-python-legacy-name-") as root:
        filename=os.fsencode(root)+b"/legacy-\xff.txt"
        with open(filename,"wb") as file:
            file.write(b"ordinary empty test text\n")
        for kind in ("before","after"):
            run(kind,root)

