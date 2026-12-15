"""Drive the four shipped example entry points over stdio, offline in a new fixture."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile

MOD = {
    "agent": ("agent-worker/agent.py", "workflow", "python_agent_loop", "select_one"),
    "prep": ("context-preparation-process/prepare.py", "hook", "python_suffix", "ordered_many"),
    "search": ("search-process/search.py", "tool", "python_rg", "ordered_many"),
    "tgrep": ("tgrep-search/tool.py", "tool", "tgrep_search", "ordered_many"),
}
VERSION = "proteus.component/v1"
def enc(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
def fixture(kind):
    _, slot, mid, composition = MOD[kind]
    return dict(protocol_version=VERSION, component_id="plug-候補", exports=[
        dict(slot=slot, module_id=mid, contract_version="v1", composition=composition,
             module_config={}, host_features=[]),
    ])
def init(params):
    return dict(jsonrpc="2.0", id="h:7:0", method="initialize", params=params)
def invocation(slot, mid, method, value, seq):
    name = f"h:7:{seq}"
    return dict(jsonrpc="2.0", id=name, method=method, params=dict(
        export=dict(slot=slot, module_id=mid),
        lineage=dict(root_invocation_id=name, parent_invocation_id=None, depth=0),
        params=value))
def edit(params, **fields):
    candidate = deepcopy(params)
    candidate["exports"][0].update(fields)
    return candidate

def tests(kind):
    """Each error carries a separate expected first diagnostic, independent of A/B."""
    seed = fixture(kind)
    proto = "unsupported component protocol"
    component = "component_id must be a non-empty string"
    exports = {
        "agent": "python agent component requires exactly one export",
        "prep": "python preparation component requires exactly one export",
        "search": "python search component requires explicit exports",
        "tgrep": "tgrep component requires exactly one tool export",
    }[kind]
    bad_identity = {
        "agent": "unsupported initialize identity:",
        "prep": "unsupported initialize export:",
        "search": "unsupported initialize export:",
        "tgrep": "expected tool/tgrep_search v1 ordered_many",
    }[kind]
    bad_config = "tgrep config accepts only binary and index_path" if kind == "tgrep" else (
        "module config must be an object" if kind == "agent" else
        "initialize module_config must be an object")
    features = "host_features must contain unique nonempty strings"
    meta = "_meta requires namespaced object keys"
    shape = "initialize params fields mismatch:"
    yield "base", seed, None
    yield "named-component", {**seed, "component_id":"  γ  "}, None
    yield "metadata", {**seed, "_meta":{"owner/tag":["v",2], "maps/keys/remaining":{"a":3}}}, None
    yield "empty-metadata", {**seed, "_meta":{}}, None
    yield "features", edit(seed, host_features=["x","x ","μ"]), None
    configs = {
        "agent": {"max_tool_rounds":4, "system_instructions":"  Driver starts here  "},
        "prep": {"trigger_messages":1,"retain_user_turns":1},
        "search": {"reserved_future":None},
        "tgrep": {"binary":"fixture-binary","index_path":"fixture-index"},
    }
    yield "configured", edit(seed, module_config=configs[kind]), None
    for i, item in enumerate((None, False, 0, [], "ordinary string")):
        yield f"params-{i}", item, "initialize params must be an object"
    for key in seed:
        yield f"missing-{key}", {k:v for k,v in seed.items() if k!=key}, shape
    yield "unknown-field", {**seed, "other":None}, shape
    yield "shape-before-version", {**seed,"other":None,"protocol_version":"wrong"}, shape
    for i, value in enumerate((None, [], {"":0}, {"x":0}, {"/tag":0}, {"x/":0}, {"m x/tag":0})):
        yield f"metadata-invalid-{i}", {**seed, "_meta":value, "component_id":None,
                                       "protocol_version":"wrong"}, meta
    for i, value in enumerate((None, "proteus.component/v0", True, {"kind":"v1"}, "протокол")):
        expected = proto if kind == "tgrep" else f"{proto}: {value!r}"
        yield f"version-and-id-{i}", {**seed,"protocol_version":value,"component_id":"", "exports":[]}, expected
    for i, value in enumerate((None, False, 2, [], "", "  ", "\u2003\t")):
        yield f"component-id-{i}", {**seed,"component_id":value,"exports":[]}, component
    for i, value in enumerate((None, {}, [], False, "no")):
        yield f"exports-{i}", {**seed,"exports":value}, exports
    for i, value in enumerate((None, [], "wrong")):
        yield f"export-object-{i}", {**seed,"exports":[value]}, "initialize export must be an object"
    for key in seed["exports"][0]:
        changed = deepcopy(seed)
        changed["exports"][0].pop(key)
        yield f"export-missing-{key}", changed, "initialize export fields mismatch:"
    yield "extra-export-key", edit(seed, unrelated=False), "initialize export fields mismatch:"
    for key in ("slot","module_id","contract_version","composition"):
        yield f"wrong-{key}", edit(seed, **{key:"wrong"}), bad_identity
        changed = {key:"wrong","host_features":None,"module_config":False}
        yield f"{key}-before-leaf-validation", edit(seed, **changed), bad_identity
    for i, value in enumerate((None, False, "", [], "bad")):
        yield f"config-type-{i}", edit(seed, module_config=value), bad_config
    for i, value in enumerate((None, False, {}, ["x", "x"], [""], ["  "], [1])):
        yield f"features-{i}", edit(seed, host_features=value), features
    priority = features if kind in ("agent","tgrep") else bad_config
    yield "config-and-features-order", edit(seed, module_config=False,host_features=None), priority
    if kind == "search":
        other = {**seed["exports"][0], "slot":"context_provider"}
        yield "both-exports-tool-first", {**seed,"exports":[seed["exports"][0],other]}, None
        yield "both-exports-provider-first", {**seed,"exports":[other,seed["exports"][0]]}, None
        yield "provider-only", {**seed,"exports":[other]}, None
        yield "duplicate-choice-before-config", {**seed,"exports":[seed["exports"][0],
            {**seed["exports"][0],"module_config":None,"host_features":None}]}, "duplicate export: tool"
        yield "missing-effects-2nd-export", {**seed, "exports":[seed["exports"][0],None]}, (
            "initialize export must be an object")
    else:
        yield "extra-export-count", {**seed,"exports":[seed["exports"][0],seed["exports"][0]]}, exports
        yield "count-before-shape", {**seed,"exports":[None,False]}, exports

def compare_id_and_manifest(result, params):
    manifest = result["result"]
    assert manifest == dict(protocol_version=VERSION,component_id=params["component_id"],exports=[
        {**{k:entry[k] for k in ("slot","module_id","contract_version","composition")},
         "module_features":[], "config_schema":None} for entry in params["exports"]
    ]), (manifest, params)

def followups(kind, label, params):
    # Perform ordinary invocations only after selected valid initializations.
    if label not in {"base","configured","both-exports-provider-first","provider-only"}:
        return []
    _, slot, mid, _ = MOD[kind]
    if kind == "agent":
        return [("run",slot,dict(task={"text":"fixture question","cwd":"."},
            history=[{"id":"fixture-user","role":"User","parts":[]}],
            runtime=dict(execution_id="x",conversation={"session_id":"s","thread_id":"t","turn_id":"h"},
                         model_ref={"provider":"local-fixture","model":"fake"},
                         instructions=[],intent=None,continuation=None,permission_mode="normal",
                         reasoning=None,max_input_tokens=4096,model_context=None,interrupted_turns=[],
                         model_timeout_ms=10,context_timeout_ms=10,workflow_timeout_ms=20)))]
    if kind == "prep":
        messages = [dict(role="User",parts=[dict(scope="conversation",text="old")]),
                    dict(role="Assistant",parts=[dict(scope="conversation",text="answer")]),
                    dict(role="User",parts=[dict(scope="conversation",text="latest")])]
        request=dict(messages=messages, request=None, token_estimate=None,
                     window_tokens=500, reason="fixture")
        return [("hook.invoke",slot,dict(event=dict(event="before_context",input=request,
            output=dict(messages=messages,changed=False),target=None,model_capabilities=None),
            attribution=None,cwd=".",conversation=None))]
    rows=[]
    for export in params["exports"]:
        slot = export["slot"]
        if slot == "context_provider":
            rows.append(("catalog",slot,None))
            rows.append(("provide",slot,dict(
                input=dict(provider_id="python_rg", task=dict(cwd=".",text="fixture"),
                           metadata=dict(text="needle",cwd=".",max_results=1,use_case=None,
                                         starts_with=["src/"],ends_with=[".txt"])),
                attribution=dict(execution_id="fixture",agent=None),skills={})))
        else:
            rows.append(("list",slot,None))
            rows.append(("invoke",slot,dict(
                call=dict(id="fixture-search",name="search",args={"query":"needle","max_results":
                    0 if kind=="tgrep" else 1}, surface="function",raw_arguments=None),
                cwd=".",attribution=dict(execution_id="fixture",agent=None),skills={})))
    return rows

def on_host_call(kind, label, frame):
    assert kind=="agent"
    method=frame["method"]
    args=frame["params"]["params"]
    if method=="host.runtime.status":
        return dict(cancelled=False,queued_user_messages=[])
    if method=="host.events.emit":
        return {}
    if method=="host.context.build":
        return dict(chunks=[],token_estimate=0)
    if method=="host.tools.select":
        return dict(output={"tools":[]},candidates=[])
    if method=="host.model.stream.start":
        assert args["request"]["instructions"] == [
            {"kind":"System","text":("  Driver starts here  " if label=="configured" else
            "You are a modular agent. Use tools when needed, then answer the user directly."),"priority":100}]
        return {"stream_id":"fixture-model"}
    if method=="host.model.stream.next":
        model = dict(messages=[dict(id="m-a",role="Assistant",
                                    parts=[dict(payload={"Text":{"text":"fixture answer"}})])],
                     tool_calls=[],finish_reason="Stop",usage=None,end_turn=True,
                     provider_metadata={})
        return dict(type="response",response=model)
    if method=="host.history.checkpoint":
        return dict(history=args["history"],messages=args["history"]["new_messages"],revision=1)
    raise AssertionError(frame)

def validate_followup(kind, label, method, frame):
    answer = frame["result"]
    if kind=="agent":
        assert answer["status"]=="success" and answer["result"]["output"]["text"]=="fixture answer"
    elif kind=="prep":
        result=answer["result"]
        assert result["action"]=="context_preparation"
        output=result["output"]
        assert len(output["messages"]) == (1 if label=="configured" else 3)
        assert bool(output["changed"]) == (label=="configured")
    elif method=="catalog":
        assert answer=={"result":None}
    elif method=="list":
        assert answer["result"][0]["spec"]["name"]=="search"
    elif method=="provide":
        assert len(answer["result"])==1 and answer["result"][0]["path"]=="src/one.txt"
    elif kind=="search":
        assert answer["result"]["ok"] and answer["result"]["output"]=="src/one.txt:1: needle fixture"
    else:
        assert answer["result"]["ok"] and answer["result"]["output"]=="(no matches)"

def call(root, work, kind, label, params, expected, raw=None):
    file, _, mid, _ = MOD[kind]
    env = dict(PATH=os.pathsep.join({str(Path(shutil.which("rg")).parent):None,"/usr/bin":None,"/bin":None}),
              LANG="C.UTF-8",HOME=str(work),TMPDIR=str(work),PYTHONHASHSEED="0")
    with subprocess.Popen([sys.executable,"-B",str(root/file)],cwd=work,env=env,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
        outputs, inputs = [], []
        def send(value):
            msg = enc(value).encode("utf-8") + b"\n"
            inputs.append(msg.decode())
            proc.stdin.write(msg)
            proc.stdin.flush()
        def receive():
            r,_,_=select.select([proc.stdout],[],[],8)
            assert r, (kind,label,"timeout")
            msg=proc.stdout.readline().decode("utf-8")
            assert msg.endswith("\n"), (kind,label,msg)
            outputs.append(msg)
            return json.loads(msg)
        try:
            send(init(params) if raw is None else raw)
            first=receive()
            assert first["id"] == ("h:7:0" if raw is None else raw.get("id","h:0:0"))
            if expected is not None:
                err=first["error"]
                assert err["code"]==-32602 and expected in err["message"], (kind,label,first,expected)
                # Legacy tgrep diagnostic must not gain detail, and other examples must not lose it.
                literal={"unsupported component protocol","component_id must be a non-empty string"}
                if expected in literal:
                    full = ("initialize " + expected if kind != "tgrep" and expected.startswith(
                            "component_id") else expected)
                    assert err["message"]==full, (kind,label,err,full)
            else:
                compare_id_and_manifest(first,params)
                for seq,(method,slot,value) in enumerate(followups(kind,label,params),1):
                    invoke=invocation(slot,mid,method,value,seq)
                    send(invoke)
                    for i in range(40):
                        response=receive()
                        if response["id"]==invoke["id"]:
                            break
                        assert response["id"]==f"m:7:{i+1}"
                        send(dict(jsonrpc="2.0",id=response["id"],result=on_host_call(kind,label,response)))
                    else:
                        raise AssertionError("non-terminating fixture callbacks")
                    validate_followup(kind,label,method,response)
            proc.stdin.close()
            assert proc.wait(timeout=8)==(2 if expected is not None else 0), (kind,label,proc.returncode)
            assert not proc.stderr.read() and not proc.stdout.read(), (kind,label,"unexpected output")
            return dict(kind=kind,label=label,inputs=inputs,outputs=outputs,status=proc.returncode)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=8)

def main():
    root=Path(sys.argv[1]).resolve()/ "examples/modules"
    target=Path(sys.argv[2])
    count = accepted = invocations = callbacks = 0
    with tempfile.TemporaryDirectory(prefix="core-example-init-") as tmp, target.open("wb") as trace:
        work=Path(tmp)
        (work/"src").mkdir()
        (work/"src/one.txt").write_text("needle fixture\n",encoding="utf-8")
        for kind in MOD:
            stock=fixture(kind)
            wrong_rpc={**init(stock),"jsonrpc":"1.0"}
            wrong_id={**init(stock),"id":"h:7:1"}
            wrong_method={**init(stock),"method":"start"}
            requests=[(label,params,expected,None) for label,params,expected in tests(kind)]
            requests.extend([("rpc-before-init",None,"JSON-RPC version must be 2.0",wrong_rpc),
                ("id-before-init",None,"initialize id sequence must be zero",wrong_id),
                ("method-before-init",None,"first request must be initialize",wrong_method)])
            for args in requests:
                record=call(root,work,kind,*args)
                trace.write(enc(record).encode()+b"\n")
                count+=1
                accepted+=not record["status"]
                invocations+=sum(json.loads(line).get("id","").startswith("h:7:") and
                                 json.loads(line).get("method")!="initialize" for line in record["inputs"]
                                 if record["status"]==0)
                callbacks+=sum(json.loads(line).get("id","").startswith("m:7:") for line in record["outputs"])
    print(f"{count} initialize subprocesses; {accepted} accepted; {count-accepted} rejected; "
          f"{invocations} ordinary invocations; {callbacks} local callback exchanges")
    with target.open("rb") as generated:
        print(target.stat().st_size,hashlib.file_digest(generated,"sha256").hexdigest())

if __name__=="__main__":
    main()
