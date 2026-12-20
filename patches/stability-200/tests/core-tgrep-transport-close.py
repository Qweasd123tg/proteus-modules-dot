"""Exercise tgrep worker startup/EOF ownership over actual worker and SDK stdio."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys

p=argparse.ArgumentParser()
p.add_argument("before")
p.add_argument("after")
p.add_argument("core")
args=p.parse_args()
# Retire only a late fixture child reparented to this fixture after worker EOF.
libc=ctypes.CDLL(None,use_errno=True)
assert libc.prctl(36,1,0,0,0)==0

worker=r"""
import json,os,pathlib,subprocess,sys,tempfile,threading,time,types
backend_path, root, mode=sys.argv[1:]
modules=pathlib.Path(root)/"examples"/"modules"
sys.path.insert(0,str(modules))
backend=types.ModuleType("backend")
sys.modules["backend"]=backend
exec(compile(pathlib.Path(backend_path).read_text(),backend_path,"exec"),backend.__dict__)
closed=threading.Event()
real_shutdown=backend.stop_all
real_start=subprocess.Popen
def gate():
    print("GATE",file=sys.stderr,flush=True)
    closed.wait(0.20)
def stderr_file(**kwargs):
    if mode=="late":
        gate()   # Invocation was admitted but has not reached launch ownership.
    fd=os.memfd_create("tgrep-child-own-stderr")
    return os.fdopen(fd,kwargs["mode"],encoding=kwargs["encoding"])
def start(command,**kw):
    assert command[0]=="private-tgrep-fixture"
    assert command[-3]=="--" and command[-1]=="."
    if mode=="inflight":
        gate()   # Between our startup check and the real local child spawn.
    text=command[-2]
    if text=="normal":
        match={"type":"match","data":{"path":{"text":"doc.txt"},"line_number":3,
            "lines":{"text":"ordinary fixture line\n"}}}
        child_code="print("+repr(json.dumps(match))+",flush=True)"
    else:
        child_code="import time; time.sleep(20)"
    process=real_start([sys.executable,"-B","-c",child_code],**kw)
    print("CHILD",process.pid,file=sys.stderr,flush=True)
    return process
def shutdown():
    real_shutdown()
    closed.set()
    # Keep the worker alive briefly after the true finalizer to make the
    # admitted-before-EOF thread's scheduling deterministic.
    if mode in ("late","inflight"):
        time.sleep(0.40)
backend.subprocess=types.SimpleNamespace(Popen=start,DEVNULL=subprocess.DEVNULL,PIPE=subprocess.PIPE)
backend.tempfile=types.SimpleNamespace(TemporaryFile=stderr_file)
backend.stop_all=shutdown
path=modules/"tgrep-search"/"tool.py"
exec(compile(path.read_text(),str(path),"exec"),{"__name__":"__main__","__file__":str(path)})
"""

def invoke(proc,id,method,parameters):
    send(proc,{"id":id,"method":method,"params":{
        "export":export,"lineage":{"root_invocation_id":id,"parent_invocation_id":None,"depth":0},
        "params":parameters}})
def call(query):
    return {"cwd":os.getcwd(),"attribution":{"execution_id":"fixture","agent":None},"skills":[],
        "call":{"id":"search-1","name":"search","surface":"function","raw_arguments":None,
            "args":{"query":query}}}
def send(proc,message):
    proc.stdin.write(json.dumps({"jsonrpc":"2.0",**message})+"\n")
    proc.stdin.flush()
def read(stream):
    assert select.select([stream],[],[],2)[0], "wire or marker timeout"
    line=stream.readline()
    assert line,"unexpected EOF"
    return line
def close(proc):
    if not proc.stdin.closed:
        proc.stdin.close()
    assert proc.wait(3)==0
def reap_if_owned(pid):
    try:
        child,status=os.waitpid(pid,os.WNOHANG)
    except ChildProcessError:
        return False
    if child==0:
        os.kill(pid,signal.SIGKILL)
        os.waitpid(pid,0)
        return True
    return False

def run(source,mode):
    proc=subprocess.Popen([sys.executable,"-B","-c",worker,source,args.core,mode],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
        encoding="utf-8")
    consumed=[]
    pids=[]
    try:
        send(proc,{"id":"h:1:0","method":"initialize","params":{
            "protocol_version":"proteus.component/v1","component_id":"fixture-tgrep",
            "exports":[{**export,"contract_version":"v1","composition":"ordered_many",
                        "module_config":{"binary":"private-tgrep-fixture"},"host_features":[]}]}})
        assert json.loads(read(proc.stdout))["result"]["exports"][0]["module_id"]=="tgrep_search"
        if mode=="control":
            invoke(proc,"h:1:1","invoke",call("normal"))
            normal=json.loads(read(proc.stdout))
            assert normal["result"]["result"]["output"]=="doc.txt:3: ordinary fixture line"
            consumed.append(read(proc.stderr))
            invoke(proc,"h:1:2","invoke",call("cancel"))
            consumed.append(read(proc.stderr))
            send(proc,{"method":"$/cancelRequest","params":{"invocation_id":"h:1:2","cause":"user"}})
            canceled=json.loads(read(proc.stdout))
            assert canceled["error"]["code"]==-32800,canceled
            invoke(proc,"h:1:3","list",None)
            catalog=json.loads(read(proc.stdout))
            assert catalog["result"]["result"][0]["spec"]["name"]=="search"
        else:
            invoke(proc,"h:1:1","invoke",call("close"))
            assert read(proc.stderr).strip()=="GATE"
        close(proc)
        consumed+=proc.stderr.read().splitlines()
        assert all(line.startswith("CHILD ") for line in consumed),consumed
        pids=[int(line.split()[1]) for line in consumed]
        live=sum(reap_if_owned(pid) for pid in pids)
        if mode=="control":
            assert len(pids)==2 and live==0,(pids,live)
            return (normal,canceled,catalog)
        return len(pids),live
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(3)
        # Do not kill any process not identified by this exact worker as its own child.
        for pid in pids:
            reap_if_owned(pid)

export={"slot":"tool","module_id":"tgrep_search"}
for trial in range(3):
    for scenario in ("late","inflight","control"):
        old,fixed=(run(path,scenario) for path in (args.before,args.after))
        if scenario=="late":
            assert old==(1,1) and fixed==(0,0),(old,fixed)
        elif scenario=="inflight":
            assert old==(1,1) and fixed==(1,0),(old,fixed)
        else:
            assert old==fixed,(old,fixed)
    print("three before / fixed transport and cancel subprocess pairs passed")
