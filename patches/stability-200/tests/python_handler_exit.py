import json
import os
import selectors
import subprocess
import sys
import time
from pathlib import Path

SOURCES = {kind: Path(location).read_text()
           for kind, location in zip(("stock", "fixed"), sys.argv[1:3])}
ENTRY=r'''
import argparse, sys, threading, types
m=types.ModuleType("component_runtime")
sys.modules[m.__name__]=m
exec(compile(sys.argv[1],"component_runtime.py","exec"),m.__dict__)
mode=sys.argv[2]
def initialize(raw):
    if mode=="main-exit":
        raise SystemExit(7)
    values=m.require_initialize(raw)
    binding=m.require_initialize_export(values["exports"][0])
    return m.component_manifest(values["component_id"],[m.advertised_export(binding)])
def invoke(context,method,params):
    if method=="parse":
        # A legitimate library wrapping a small CLI's own argument validation.
        parser=argparse.ArgumentParser(prog="fixture",add_help=False,allow_abbrev=False)
        parser.add_argument("--limit",type=int,required=True)
        return parser.parse_args(params["argv"]).limit
    if method=="cancel-then-exit":
        stopped=threading.Event()
        context.on_cancel(stopped.set)
        print("fixture-active",file=sys.stderr,flush=True)
        if not stopped.wait(2):
            raise RuntimeError("fixture cancellation not delivered")
        print("fixture-canceled",file=sys.stderr,flush=True)
        raise SystemExit(2)
    if method=="bad-exit-value":
        class Status:
            def __str__(self): raise TypeError("unprintable local status")
        raise SystemExit(Status())
    return "working"
m.run_component(initialize,invoke)
'''
EXPORT={"slot":"tool","module_id":"cli_fixture"}

def run(variant, mode):
    p=subprocess.Popen([sys.executable,"-B","-c",ENTRY,SOURCES[variant],mode],
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    buffers={p.stdout:b"",p.stderr:b""}
    def send(obj):
        p.stdin.write((json.dumps({"jsonrpc":"2.0",**obj})+"\n").encode())
        p.stdin.flush()
    def receive(stream, maxwait=2):
        end=time.monotonic()+maxwait
        with selectors.DefaultSelector() as sel:
            sel.register(stream,selectors.EVENT_READ)
            while b"\n" not in buffers[stream]:
                if not sel.select(max(0,end-time.monotonic())):
                    raise TimeoutError("expected complete worker frame")
                chunk=os.read(stream.fileno(),65536)
                if not chunk:
                    return b""
                buffers[stream]+=chunk
        line,buffers[stream]=buffers[stream].split(b"\n",1)
        return line
    def invoke(seq,method,params=None):
        key=f"h:1:{seq}"
        send({"id":key,"method":method,"params":{"export":EXPORT,
                "lineage":{"root_invocation_id":key,"parent_invocation_id":None,"depth":0},"params":params}})
        return key
    def rpc():
        return json.loads(receive(p.stdout))
    try:
        send({"id":"h:1:0","method":"initialize","params":{
            "protocol_version":"proteus.component/v1","component_id":"real-cli-fixture",
            "exports":[{**EXPORT,"contract_version":"v1","composition":"ordered_many",
                        "module_config":{},"host_features":[]}]}})
        if mode=="main-exit":
            assert p.wait(timeout=2)==7 and not p.stdout.read()
            return "main exit stays exit 7 without changing initializer routing"
        assert rpc()["result"]["exports"][0]["module_id"]=="cli_fixture"
        for i in range(12):
            bad=invoke(i*2+1,"parse",{"argv":["--limit","non-numeric"]})
            while b"invalid int value:" not in (line:=receive(p.stderr)):
                assert line
            if variant=="fixed":
                assert rpc()=={"jsonrpc":"2.0","id":bad,"error":{
                    "code":-32603,"message":"invocation handler exited: 2"}}
            healthy=invoke(i*2+2,"parse",{"argv":["--limit","27"]})
            assert rpc()=={"jsonrpc":"2.0","id":healthy,"result":27}
        pending=invoke(25,"cancel-then-exit")
        assert receive(p.stderr)==b"fixture-active"
        send({"method":"$/cancelRequest","params":{"invocation_id":pending,"cause":"user"}})
        assert receive(p.stderr)==b"fixture-canceled"
        if variant=="fixed":
            assert rpc()=={"jsonrpc":"2.0","id":pending,"error":{
                "code":-32800,"message":"invocation handler exited: 2"}}
        odd=invoke(26,"bad-exit-value")
        if variant=="fixed":
            assert rpc()=={"jsonrpc":"2.0","id":odd,"error":{
                "code":-32603,"message":"invocation handler exited"}}
        sibling=invoke(27,"status")
        assert rpc()=={"jsonrpc":"2.0","id":sibling,"result":"working"}
        # Let the fixture invocation threads retire before interpreter shutdown.
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout, selectors.EVENT_READ)
            assert not buffers[p.stdout] and not sel.select(0.05), "unexpected extra terminal"
        p.stdin.close()
        assert p.wait(timeout=2)==0
        assert buffers[p.stdout]+p.stdout.read()==b""
        return "UI/host sibling unaffected; missing terminals" if variant=="stock" else "12 CLI errors, 1 canceled exit, 1 non-scalar exit all exactly once"
    finally:
        if p.poll() is None:
            p.kill(); p.wait(timeout=2)
        for stream in (p.stdin,p.stdout,p.stderr):
            stream.close()

for i in range(3):
    for variant in ("stock","fixed"):
        for mode in ("invoke","main-exit"):
            print(i+1,variant,mode,run(variant,mode),flush=True)
