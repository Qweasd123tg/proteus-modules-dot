import json
import os
import select
import subprocess
import sys
import time

from pathlib import Path

SOURCE = {"stack":Path(sys.argv[1]).read_text(), "stackFix":Path(sys.argv[2]).read_text()}
HISTORY = "legitimate-test-transcript " * 300000
CONFIG = "system instructions followed by more context " * 33000
export = {"slot":"workflow", "module_id":"fixture-workflow"}

WORKER = r'''
import gc, json, os, sys, threading, time, tracemalloc, types
command, measure, source = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
m = types.ModuleType("component_runtime")
sys.modules[m.__name__] = m
exec(compile(source,"component_runtime.py","exec"),m.__dict__)
def initialize(raw):
    values=m.require_initialize(raw)
    binding=m.require_initialize_export(values["exports"][0])
    assert binding["module_config"]["instructions"].startswith("system")
    return m.component_manifest(values["component_id"],[m.advertised_export(binding)])
def invoke(ctx,method,params):
    if method=="run":
        return len(params["message_history"])
    if method=="reload":
        data=ctx.host_call("host.fixture.history",{})
        return len(data["message_history"])
    if method=="list":
        return {"ok":True}
    raise RuntimeError(method)
runtime=m.ComponentRuntime(initialize,invoke)
def monitor():
    while os.read(command,1):
        while True:
            with runtime._active_lock:
                active=bool(runtime._active)
            if not active:
                break
            time.sleep(0.001)
        # Do not count the invocation thread's arguments that are normally
        # alive until it returns, or startup locals before the next wait.
        time.sleep(0.025)
        gc.collect()
        current,_peak=tracemalloc.get_traced_memory()
        os.write(measure,f"{current}\n".encode())
threading.Thread(target=monitor,daemon=True).start()
tracemalloc.start()
raise SystemExit(runtime.run())
'''

def run(name, source):
    command_read, command_write=os.pipe()
    measure_read, measure_write=os.pipe()
    child=subprocess.Popen([sys.executable,"-B","-c",WORKER,
                            str(command_read),str(measure_write),source],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                            pass_fds=(command_read,measure_write))
    os.close(command_read); os.close(measure_write)
    measurements={}
    def send(value):
        frame=(json.dumps({"jsonrpc":"2.0",**value},ensure_ascii=False)+"\n").encode()
        assert len(frame) <= 8*1024*1024
        child.stdin.write(frame)
        child.stdin.flush()
    def receive():
        if not select.select([child.stdout],[],[],8)[0]:
            raise TimeoutError("worker response")
        line=child.stdout.readline()
        if not line:
            raise RuntimeError(child.stderr.read(1000).decode())
        return json.loads(line)
    def sample(phase):
        os.write(command_write,b"?")
        if not select.select([measure_read],[],[],3)[0]:
            raise TimeoutError("memory probe")
        measurements[phase]=int(os.read(measure_read,256))
        try:
            with open(f"/proc/{child.pid}/smaps_rollup") as file:
                pss = {v.split()[0].rstrip(":"):int(v.split()[1])
                       for v in file if v.startswith(("Pss:", "Pss_Anon:"))}
            print(name, phase, "pss_kib", pss)
        except OSError:
            pass
    def start(i,method,params):
        invocation_id=f"h:7:{i}"
        send({"id":invocation_id,"method":method,
              "params":{"export":export,"params":params,
                        "lineage":{"root_invocation_id":invocation_id,
                                   "parent_invocation_id":None,"depth":0}}})
        return invocation_id
    try:
        send({"id":"h:7:0","method":"initialize",
              "params":{"protocol_version":"proteus.component/v1",
                        "component_id":"fixture-component",
                        "exports":[{**export,"contract_version":"v1","composition":"select_one",
                                    "host_features":[],"module_config":{"instructions":CONFIG}}]}})
        initialized=receive()
        assert initialized["result"]["exports"][0]["module_id"]==export["module_id"], initialized
        sample("init")
        for i in range(1,4):
            key=start(i,"run",{"message_history":HISTORY})
            response=receive()
            assert response=={"jsonrpc":"2.0","id":key,"result":len(HISTORY)},response
            sample(f"run{i}")
        key=start(4,"reload",{})
        request=receive()
        assert request["method"]=="host.fixture.history" and request["params"]["invocation_id"]==key
        data=HISTORY+" Кириллица 😀\u2028wiki"
        send({"id":request["id"],"result":{"message_history":data}})
        response=receive()
        assert response=={"jsonrpc":"2.0","id":key,"result":len(data)},response
        sample("callback")
        canceled=start(6,"reload",{})
        request=receive()
        assert request["params"]["invocation_id"]==canceled, request
        send({"method":"$/cancelRequest","params":{"invocation_id":canceled,"cause":"user"}})
        send({"id":request["id"],"error":{"code":-32800,"message":"canceled"}})
        response=receive()
        assert response["id"]==canceled and response["error"]["code"]==-32800,response
        child.stdin.write(b"\t \r\n\n")
        child.stdin.flush()
        key=start(7,"list",None)
        assert receive()=={"jsonrpc":"2.0","id":key,"result":{"ok":True}}
        sample("small")
        child.stdin.close()
        assert child.wait(timeout=3)==0
        print(name,measurements)
        return measurements
    finally:
        os.close(command_write); os.close(measure_read)
        if child.poll() is None:
            child.kill()
            child.wait(timeout=2)
        for stream in (child.stdin,child.stdout,child.stderr):
            stream.close()

for i in range(2):
    old=run("stock", SOURCE["stack"])
    new=run("fixed", SOURCE["stackFix"])
    assert old["init"]-new["init"] >= len(CONFIG), (old,new)
    for phase in ("run1","run2","run3","callback"):
        assert old[phase]-old["small"] > len(HISTORY)*0.97, (old,new,phase)
        assert new[phase]-new["small"] < 65536, (old,new,phase)
