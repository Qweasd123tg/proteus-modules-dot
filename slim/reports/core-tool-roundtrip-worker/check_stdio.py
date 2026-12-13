#!/usr/bin/env python3
"""Compare two isolated Proteus Core trees. Only stock fixture Python processes run."""
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import uuid

if not __debug__:
    raise SystemExit("Do not disable assertions.")
OLD, NEW = [Path(arg).resolve() for arg in sys.argv[1:]]
TEST = Path("crates/proteus-core/tests")
F = TEST / "fixtures"
RUNTIME = Path("examples/modules/component_runtime.py")
MODES = {"code_mode": "code_mode_model.py", "fixture__echo": "mcp_roundtrip_model.py"}
TOOL = "tool_roundtrip_model.py"
ENV = {"PATH": os.defpath, "PYTHONHASHSEED": "0", "PYTHONUTF8": "1", "LC_ALL": "C.UTF-8"}
SENTINEL = '70e84d99-6416-4e4b-ae1a-4c19b6d81697'
DATA = "раунд 🧪\n\\\"\u2028" + SENTINEL
DESC = {"adapter_id": "synthetic", "capabilities": {}, "metadata": DATA}
CFG = {"descriptor": DESC, "code": DATA}
assert (OLD/RUNTIME).read_bytes() == (NEW/RUNTIME).read_bytes()
assert not (OLD/F/TOOL).exists() and all(not (NEW/F/name).exists() for name in MODES.values())
for file, arg in [(TEST/"module_swap"/"code_mode.rs", "code_mode"), (TEST/"mcp_client.rs", "fixture__echo")]:
    call = (NEW / file).read_text()
    joined = " ".join(call.split())
    assert joined.count(TOOL) == 1 and f'{TOOL}"), "{arg}"]' in joined
    assert all(name not in joined for name in MODES.values())


def wire(obj):
    if isinstance(obj, bytes):
        return obj
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"


def init(config=CFG, **change):
    export = {"slot": "model", "module_id": "fake", "contract_version": "v14",
              "composition": "select_one", "module_config": config, "host_features": []}
    export.update(change)
    return {"jsonrpc": "2.0", "id": "h:7:0", "method": "initialize",
            "params": {"protocol_version": "v3", "component_id": "test-model", "exports": [export]}}


def invoke(idx, method, params):
    rid = f"h:7:{idx}"
    return {"jsonrpc":"2.0", "id":rid, "method":method, "params":{
        "export":{"slot":"model","module_id":"fake"},
        "lineage":{"root_invocation_id":rid,"parent_invocation_id":None,"depth":0}, "params":params}}


def stream(*results, tools=()):
    messages = [{"role":"User","parts":[{"payload":{"Text":{"text":DATA}}}]}]
    for result in results:
        messages.append({"role":"Tool","parts":[{"payload":{"ToolResult":{"result":result}}}]})
    req = {"messages":messages}
    if tools is not None:
        req["tools"] = [{"name": tool} if isinstance(tool, str) else tool for tool in tools]
    return {"request":req,"stream":True}


def cases(mode):
    mcp = mode == "fixture__echo"
    other = "code_mode" if mcp else "fixture__echo"
    yield "empty", [], 1
    for name, bad in [
        ("invalid-initial-json", b"{\n"), ("invalid-object", []),
        ("bad-version", dict(init(), jsonrpc="1.0")),
        ("bad-method", dict(init(), method="describe")),
        ("bad-direction", dict(init(), id="m:7:0")),
        ("bad-id", dict(init(), id="h:7:1")),
        ("no-exports", dict(init(), params={"exports":[]})),
        ("no-component", dict(init(), params={"exports":init()["params"]["exports"]})),
        ("wrong-slot", init(slot="workflow")), ("wrong-version", init(contract_version="v13")),
        ("wrong-composition", init(composition="ordered_many")),
    ]:
        yield name, [bad], 2
    for key in ("slot","module_id","contract_version","composition","module_config"):
        obj=init()
        del obj["params"]["exports"][0][key]
        yield "missing-"+key,[obj],2
    for name, cfg in [("no-descriptor",{"code":DATA}),("none-config",None),("list-config",[])]:
        if mcp:
            yield name,[init(cfg)],2
        else:
            yield name,[init(cfg),invoke(1,"describe",None),invoke(2,"stream",stream(tools=[mode])),
                        invoke(3,"stream",stream({"output":DATA}))],0
    # The old fixtures inspect only the first export, not protocol_version.
    permissive = init()
    permissive["params"]["protocol_version"] = "vX"
    permissive["params"]["exports"].append({"slot":"other"})
    yield "first-export-only", [permissive,invoke(1,"describe",{})],0
    ok, failed, no_text = {"output":DATA,"error":"not-used"}, {"output":"","error":"oops"}, {"output":""}
    for name, cfg in [("regular", CFG), ("fail", dict(CFG, fail_after_result=True)),
                      ("no-code", {"descriptor":DESC}), ("empty-code", dict(CFG,code="")),
                      ("null-descriptor", {"descriptor":None,"code":None})]:
        steps = [("describe",{"model":{"provider":"fake","model":"fake"}}),("catalog",None),
                 ("quota",None),("unknown",None),("stream",stream(tools=[other,mode,{}])),
                 ("stream",stream(tools=[other])),("stream",stream(tools=[])),
                 ("stream",stream(tools=[{},mode])),("stream",stream(tools=None)),
                 ("stream",stream(ok,tools=None)),("stream",stream(failed)),("stream",stream(no_text)),
                 ("stream",stream({"output":None,"error":"null"})),("stream",stream({"output":False})),
                 ("stream",stream({"output":{"nested":"value"}})),("stream",stream({"error":"absent"})),
                 ("stream",stream(ok,failed)),("stream",stream(failed,ok,tools=None)),
                 ("stream",stream({},ok)),("stream",stream(None)),
                 ("stream",{}),("stream",{"request":{}}),("stream",{"request":{"messages":[{}]}}),
                 ("stream",{"request":{"messages":[{"parts":[{"payload":{"ToolResult":{}}}]}]}}),
                 ("stream",stream(tools=[mode])),("describe",None)]
        yield name,[init(cfg)]+[invoke(i,*step) for i,step in enumerate(steps,1)],0
    yield "one-message-multiple-results", [init(), invoke(1,"stream",{"request":{"messages":[
        {"parts":[{"payload":{"ToolResult":{"result":failed}}},{"payload":{"ToolResult":{"result":ok}}}]}]}})],0
    yield "no-op-cancel", [init(), b'\n{"jsonrpc":"2.0","method":"$/cancelRequest","params":{"invocation_id":"h:7:99","cause":"timeout"}}\n' + wire(invoke(1,"describe",None))],0


def argv(tree,mode):
    return [sys.executable,"-B",str(tree/F/(MODES[mode] if tree==OLD else TOOL))]+([] if tree==OLD else [mode])


def exchange(tree, mode, steps, status):
    replies = []
    with subprocess.Popen(argv(tree,mode),bufsize=0,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,env=ENV) as process:
        try:
            for message in steps:
                process.stdin.write(wire(message))
                assert select.select([process.stdout],[],[],5)[0],"no reply"
                reply = process.stdout.readline()
                assert reply.endswith(b"\n") and json.loads(reply)["jsonrpc"]=="2.0",reply
                replies.append(reply)
            out,err=process.communicate(timeout=5)
            assert (process.returncode,out,err)==(status,b"",b""),(process.returncode,out,err)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    return replies


def normalize(replies):
    """Keep exact wire bytes. Replace only generated UUID fields, checking aliasing."""
    seen = set()
    for line in replies:
        parsed=json.loads(line)
        if isinstance(parsed.get("result"),dict) and "terminal" in parsed["result"]:
            response=parsed["result"]["terminal"]["response"]
            msg,=response["messages"]
            part,=msg["parts"]
            values=[(msg["id"],1),(part["part_id"],1)]
            if response["tool_calls"]:
                call,=response["tool_calls"]
                assert part["payload"]["ToolCall"]["call"]==call
                values.append((call["id"],2))
            for value,count in values:
                item=uuid.UUID(value)
                assert item.version==4 and str(item)==value and value not in seen and value!=SENTINEL
                seen.add(value)
                marker=wire(value)[:-1]
                assert line.count(marker)==count
                line=line.replace(marker,f'"<id-{len(seen)}>"'.encode())
        yield line


def fatal_cases():
    bad=invoke(1,"describe",None)
    bad["params"]["lineage"]["depth"]=-1
    return [dict(invoke(1,"describe",None),id="h:8:1"),bad,invoke(1,"",None),
            dict(invoke(1,"describe",None),params={}),[],b"{\n"]


def invalid_frame(tree,mode,frame):
    proc=subprocess.run(argv(tree,mode),input=wire(init())+wire(frame),capture_output=True,timeout=5,env=ENV)
    assert proc.returncode==1 and len(proc.stdout.splitlines())==1 and proc.stderr.startswith(b"Traceback")
    # Fatal protocol exceptions have different source paths/line numbers in traceback.
    return proc.returncode,proc.stdout,proc.stderr.splitlines()[-1]


totals={}
for mode in MODES:
    receipt=hashlib.sha256()
    frames=clean=failed=tool=messages=0
    codes={}
    for name,steps,status in cases(mode):
        old=list(normalize(exchange(OLD,mode,steps,status)))
        new=list(normalize(exchange(NEW,mode,steps,status)))
        assert old==new,(mode,name,next((pair for pair in zip(old,new) if pair[0]!=pair[1]),None))
        frames+=len(new)
        if status: failed+=1
        else: clean+=1
        receipt.update(wire([name,status]))
        for line in new:
            receipt.update(line)
            row=json.loads(line)
            if "error" in row:
                code=str(row["error"]["code"])
                codes[code]=codes.get(code,0)+1
            elif isinstance(row["result"],dict) and "terminal" in row["result"]:
                resp=row["result"]["terminal"]["response"]
                if resp["tool_calls"]:
                    call,=resp["tool_calls"]
                    assert call["name"]==mode
                    assert call["surface"]=="function" and resp["finish_reason"]=="ToolCalls"
                    assert call["args"]==({} if mode=="fixture__echo" else {"code":steps[0]["params"]["exports"][0]["module_config"]["code"]})
                    tool+=1
                else:
                    assert resp["finish_reason"]=="Stop"
                    messages+=1
    fatal=fatal_cases()
    for frame in fatal:
        before,after = [invalid_frame(tree,mode,frame) for tree in (OLD,NEW)]
        assert before==after,(mode,frame,before,after)
    totals[mode]=dict(raw_frames=frames,clean_sessions=clean,rejected_or_empty_sessions=failed,
                      error_frames=codes,call_frames=tool,text_frames=messages,normalized_sha256=receipt.hexdigest(),
                      fatal_envelopes=len(fatal))
invalid=[[],["bogus"],["code_mode","fixture__echo"],[""],["fixture__echo","extra"]]
for args in invalid:
    check=subprocess.run([sys.executable,"-B",str(NEW/F/TOOL),*args],input=b"",env=ENV,capture_output=True,timeout=5)
    assert (check.returncode,check.stdout,check.stderr)==(1,b"",b"expected code_mode or fixture__echo\n")
print(json.dumps(dict(modes=totals,rejected_argv=len(invalid),python=sys.version.split()[0],
                      runtime_sha256=hashlib.sha256((NEW/RUNTIME).read_bytes()).hexdigest()),indent=2))
