import json, os, select, shutil, subprocess, sys, tempfile
from pathlib import Path

sources = {kind: Path(path).read_text() for kind,path in zip(
    ("before","after","component_runtime","search_contract"),sys.argv[1:5])}
ENTRY=r'''
import json,os,subprocess,sys,types
sources=json.loads(sys.argv[1])
for name in ("component_runtime","search_contract"):
    module=types.ModuleType(name)
    sys.modules[name]=module
    exec(compile(sources[name],name+".py","exec"),module.__dict__)
payload=None if sys.argv[2]=="use-files" else bytes.fromhex(sys.argv[2])
real=subprocess.Popen
def launch(args,**kw):
    assert args[0]=="rg" and args[-1]==".",(args,kw)
    rd,wr=os.pipe()
    try:
        os.write(wr,payload)
    finally:
        os.close(wr)
    try:
        kw["stdin"]=rd
        return real([*args[:-1],"-"],**kw)
    finally:
        os.close(rd)
if payload is not None:
    subprocess.Popen=launch
name="/fixture/examples/modules/search-process/search.py"
exec(compile(sources["search"],name,"exec"),dict(__name__="__main__",__file__=name))
'''
def probe(variant, label, payload, cwd="/tmp"):
    data=dict(sources,search=sources[variant])
    p=subprocess.Popen([sys.executable,"-B","-c",ENTRY,json.dumps(data),"use-files" if payload is None else payload.hex()],
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    export={"slot":"tool","module_id":"python_rg"}
    def send(value):
        p.stdin.write((json.dumps(dict(jsonrpc="2.0",**value))+"\n").encode()); p.stdin.flush()
    def recv():
        assert select.select([p.stdout],[],[],3)[0],"missing response"
        return json.loads(p.stdout.readline())
    try:
        send({"id":"h:1:0","method":"initialize","params":{"protocol_version":"proteus.component/v1",
          "component_id":"fixture","exports":[{**export,"contract_version":"v1",
          "composition":"ordered_many","module_config":{},"host_features":[]}]}})
        assert recv()["result"]["exports"][0]["module_id"]=="python_rg"
        id="h:1:1"
        send({"id":id,"method":"invoke","params":{"export":export,
              "lineage":{"root_invocation_id":id,"parent_invocation_id":None,"depth":0},
              "params":{"call":{"id":"fixture-tool-call","name":"search",
                                "args":{"query":"needle","max_results":5},"surface":"function",
                                "raw_arguments":None},
                        "cwd":cwd,"attribution":{"execution_id":"fixture","agent":None},
                        "skills":{"disabled":[]}}}})
        frame=recv()
        p.stdin.close()
        assert p.wait(timeout=2)==0
        logs=p.stderr.read().decode()
        if label=="mixed" and variant=="after":
            result=frame["result"]["result"]
            entries=result["metadata"]["chunks"]
            assert [(e["metadata"]["line"],e["content"]) for e in entries]==[(2,"needle исправно")],frame
            assert result["metadata"]["omitted_non_utf8"]==1 and "ripgrep omitted 1" in result["output"],result
            assert "ripgrep omitted 1" in logs,logs
        elif label=="filename" and variant=="after":
            result=frame["result"]["result"]
            entries=result["metadata"]["chunks"]
            assert [(e["path"],e["content"]) for e in entries]==[("visible.txt","needle valid")],frame
            assert result["metadata"]["omitted_non_utf8"]==1 and "ripgrep omitted 1" in result["output"],result
        elif label=="filename":
            assert "ripgrep returned non-text path" in frame["error"]["message"],frame
        elif label=="empty":
            assert frame["result"]["result"]["output"]=="(no matches)"
            assert "ripgrep omitted" not in logs
        elif label=="clean":
            result=frame["result"]["result"]
            assert result["metadata"]["chunks"][0]["content"]=="needle исправно"
            assert "ripgrep omitted" not in logs
        elif variant=="after":
            assert label=="all" and "ripgrep omitted 1" in frame["error"]["message"],frame
        else:
            assert "ripgrep returned non-text lines" in frame["error"]["message"],frame
        print(variant,label,"PASS",flush=True)
    finally:
        if p.poll() is None:
            p.kill(); p.wait(timeout=2)
        for stream in (p.stdin,p.stdout,p.stderr): stream.close()
assert shutil.which("rg")
for variant in ("before","after"):
    for label,payload in [
       ("mixed",b"needle\xff\n"+"needle исправно\n".encode()),
       ("all",b"needle\xff\n"),
       ("empty",b"not selected\n"),
       ("clean","needle исправно\n".encode()),
    ]:
        probe(variant,label,payload)


if os.name == "posix":
    with tempfile.TemporaryDirectory(prefix="rg-legacy-filename-") as directory:
        Path(directory, "visible.txt").write_text("needle valid\n")
        with open(os.fsencode(directory) + b"/legacy-\xff.txt", "wb") as stream:
            stream.write(b"needle hidden by path encoding\n")
        for variant in ("before", "after"):
            probe(variant, "filename", None, directory)
