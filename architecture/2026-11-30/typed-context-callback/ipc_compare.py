import json
from pathlib import Path
import subprocess
import sys
import tempfile

ATTR = {"execution_id":"00000000-0000-0000-0000-000000000001","agent":None}

def invoke(binary, work, mode):
    provider = "mock-memory" if mode in ("memory", "malformed") else "mock-search"
    config = {"memory_provider":provider,"max_search_results":0} if provider == "mock-memory" else {
        "search_provider":provider,"max_search_results":3}
    with subprocess.Popen([binary],text=True,bufsize=1,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,cwd=work) as child:
        wire=[]
        def send(value):
            child.stdin.write(json.dumps({"jsonrpc":"2.0",**value})+"\n")
            child.stdin.flush()
        def read():
            line=child.stdout.readline()
            if not line:
                raise RuntimeError(child.stderr.read())
            wire.append(line)
            return json.loads(line)
        target={"slot":"context","module_id":"simple"}
        send({"id":"h:1:0","method":"initialize","params":{"protocol_version":"v3","component_id":"typed-context-callback-fixture",
              "exports":[{**target,"contract_version":"v3","composition":"select_one","module_config":config,"host_features":[]}]}})
        assert read()["result"]["exports"][0]["module_id"]=="simple"
        ident="h:1:1"
        task={"text":"notes / тест","cwd":str(work)}
        send({"id":ident,"method":"build","params":{"export":target,
              "lineage":{"root_invocation_id":ident,"parent_invocation_id":None,"depth":0},
              "params":{"task":task,"attribution":ATTR}}})
        callback=read()
        assert callback["method"]=="host.context.provide"
        assert callback["params"]["invocation_id"]==ident
        input_=callback["params"]["params"]
        assert input_["provider_id"]==provider and input_["task"]==task
        if provider=="mock-memory":
            assert input_["metadata"]=={"text":task["text"],"limit":5}
        else:
            assert input_["metadata"]["text"]==task["text"] and input_["metadata"]["max_results"]==3
        reply={"id":callback["id"]}
        if mode=="denied":
            reply["error"]={"code":-32602,"message":"fixture: unavailable search provider"}
        elif mode=="malformed":
            reply["result"]={"bad":"not a list"}
        else:
            reply["result"]=[{"source":"fixture","content":"results & тест","path":"x.txt",
                              "score":0.7,"metadata":{"a":[-9999,0.12345678901234567,None,{"unicode":"🌱"}]},
                              "render_mode":"source_annotated"}]
        send(reply)
        output=read()
        assert output["id"]==ident
        if mode=="malformed":
            assert "expected a sequence" in output["error"]["message"]
        else:
            chunks=output["result"]["result"]["chunks"]
            assert chunks[0]["content"]==task["text"]
            if mode=="denied":
                assert "unavailable search provider" in chunks[1]["content"]
            else:
                assert chunks[1]["content"]=="results & тест" and chunks[1]["metadata"]["a"][3]=={"unicode":"🌱"}
        child.stdin.close()
        assert child.wait(timeout=5)==0,child.stderr.read()
        return wire

def main(old,new):
    old,new=(str(Path(p).resolve()) for p in (old,new))
    with tempfile.TemporaryDirectory(prefix="proteus-typed-context-callback-") as tmp:
        for mode in ("memory","search","denied","malformed"):
            a,b=[invoke(p,Path(tmp),mode) for p in (old,new)]
            assert a==b, (mode,a,b)
    print("12 byte-identical wire frames: four initialize, four callbacks, four terminal replies")

if __name__=="__main__":
    main(*sys.argv[1:])
