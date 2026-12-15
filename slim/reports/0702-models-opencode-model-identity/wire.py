"""Installed OpenCode loop + prompt hook; non-networked host, deterministic model replies."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json, os, select, subprocess, sys, tempfile
from uuid import UUID

def ident(key, instruction=False):
    raw = bytearray(sha256(key.encode("utf-8")).digest()[:16])
    raw[6] = (raw[6] & 15) | 80
    raw[8] = (raw[8] & (15 if instruction else 63)) | 128
    return str(UUID(bytes=bytes(raw)))

def msg(id,role,text):
    return dict(id=id,role=role,parts=[dict(part_id=id+"-part",provenance="user" if role=="User" else "model",
        scope="conversation",payload={"Text":{"text":text}})],metadata=None)

def synth(path,text):
    return dict(type="synthetic",text=text,metadata={"instruction":{"paths":[path]}})

def run(prefix):
    prefix=Path(prefix).resolve()
    counters=Counter()
    result=[]; variants=set(); ids=set()
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
        preload=home/"guard.mjs"
        preload.write_text("""
import {appendFileSync} from "node:fs";
import {Socket} from "node:net";
globalThis.fetch=Socket.prototype.connect=()=>{appendFileSync("network","!");throw Error("unexpected network");};
""")
        env=dict(HOME=tmp,PATH=os.environ["PATH"],LANG="C.UTF-8",TZ="UTC",XDG_CONFIG_HOME=tmp+"/conf",
                 XDG_STATE_HOME=tmp+"/state",XDG_CACHE_HOME=tmp+"/cache",XDG_DATA_HOME=tmp+"/data",
                 PROTEUS_OPENCODE_RUNTIME_DIR=tmp+"/runtime",OPENCODE_TEST_HOME=tmp,NODE_OPTIONS="--import="+preload.as_uri())
        with (home/"stderr").open("wb") as err,subprocess.Popen([prefix/"bin/proteus-opencode-module"],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,cwd=tmp,env=env) as proc:
            def send(**args):
                proc.stdin.write(json.dumps(dict(jsonrpc="2.0",**args)).encode()+b"\n");proc.stdin.flush()
            def receive():
                assert select.select([proc.stdout],[],[],30)[0],"timed out"
                line=proc.stdout.readline()
                assert line,(home/"stderr").read_text()[-400:]
                result.append(line)
                return json.loads(line)
            seq=0
            bindings=[dict(slot="workflow",module_id="opencode_loop",contract_version="v1",composition="select_one",module_config={},host_features=[]),
                      dict(slot="hook",module_id="opencode_prompt",contract_version="v1",composition="ordered_many",module_config={"agent_system":"fixture"},host_features=[])]
            def invoke(index, params, host=None, fault=None):
                nonlocal seq
                seq+=1
                binding=bindings[index]
                ref={"slot":binding["slot"],"module_id":binding["module_id"]}
                rid=f"h:1:{seq}"
                send(id=rid,method="run" if not index else "hook.invoke",params={"export":ref,"params":params,
                       "lineage":{"depth":0,"root_invocation_id":rid,"parent_invocation_id":None}})
                acted=False
                while True:
                    item=receive()
                    if item["id"]==rid:
                        assert acted==(fault is not None)
                        assert "result" in item,item
                        return item["result"]
                    assert item["params"]["invocation_id"]==rid
                    name=item["method"]
                    counters["calls"]+=1
                    if fault and name=="host.model.stream.start":
                        acted=True
                        if fault=="deny": send(id=item["id"],error={"code":-32000,"message":"fixture refused"})
                        else:
                            send(method="$/cancelRequest",params={"invocation_id":rid,"cause":fault})
                            send(id=item["id"],result={})
                    else: send(id=item["id"],result=host(name,item["params"]["params"]))
            try:
                send(id="h:1:0",method="initialize",params={"protocol_version":"proteus.component/v1","component_id":"fixture","exports":bindings})
                assert len(receive()["result"]["exports"])==2
                refs=[("openai","gpt-6.1-sol"),("anthropic","claude-sonnet-5-5"),("opencode-go","deepseek-v4.1-flash"),("local","mock"), ("workflow-alias/ж", "org/model:Δ"), ("openai-codex","gpt-6-astra")]
                for i in range(100):
                    provider,model=refs[i%len(refs)];ref=dict(provider=provider,model=model)
                    if i%3: ref.update(providerID="foreign",id="other",variant="not-the-effort")
                    route=[None, "existing", "", "сессия / 2", "00"][i%5]
                    user=["user2","", "Ж😀/\n", "id:with:digits:42", "string"*50][i%5]+str(i)
                    history=[msg(user,"User","hello")]
                    delta=synth("P"+str(i),"first")
                    history[0]["metadata"]={"opencode/synthetic":[delta,delta,synth("Q"+str(i),"second")]}
                    if i%2: history.insert(0,msg("sys","System","system instruction"))
                    if i%3==0: history.append(msg("u2","User","follow-up"))
                    chunks=[dict(source="opencode:instructions",content=f"part {j}",render_mode="verbatim") for j in range([0,1,3,12,23][i%5])]
                    runtime=dict(model_ref=ref,execution_id="exec-"+str(i),max_input_tokens=128000,instructions=[],reasoning={"effort":[None,"high","extra"][i%3]})
                    if route is not None or i%2:runtime["conversation"]={"session_id":route}
                    args=dict(task={"cwd":"/fixture","text":"hello"},history=history,runtime=runtime)
                    observed=[]
                    def host(name,p):
                        if name=="host.events.emit":
                            counters["events"]+=1
                            return {}
                        if name=="host.context.build":return {"chunks":chunks,"token_estimate":0}
                        if name=="host.context.prepare":
                            assert p["input"]["messages"]==history
                            return {"output":{"messages":history,"changed":False},"target":None}
                        if name=="host.tools.select":return {"output":{"tools":[],"metadata":None}}
                        if name=="host.model.stream.start":
                            req=p["request"]
                            assert req["model"]==ref and req["reasoning"]==runtime["reasoning"]
                            assert req["cache"]["routing_key"]==route
                            observed.append(req);rows=req["messages"][:]
                            if chunks:
                                row=rows.pop(i%2)
                                key=user+"/opencode-context"
                                assert row["id"]==ident(key)
                                assert row["metadata"] is None
                                assert len(row["parts"])==len(chunks)
                                for j,part in enumerate(row["parts"]):
                                    assert part["part_id"]==ident(key+str(j))
                                    assert part["scope"]=="request" and part["payload"]["Context"]["chunk"]==chunks[j]
                                    variants.add(part["part_id"][19])
                                counters["context_ids"]+=1+len(chunks)
                            assert rows==history
                            return {"stream_id":"mock"}
                        if name=="host.model.stream.next":
                            if i==0 and len(observed)==1:
                                counters["retry"]+=1
                                return {"type":"error","failure":{"kind":"stream_disconnected","message":"test","completed_messages":[]}}
                            return {"type":"response","response":dict(finish_reason="Stop",messages=[msg("assistant","Assistant","OK")],tool_calls=[],usage=None)}
                        if name=="host.history.checkpoint":
                            assert p["history"]["new_messages"]==[msg("assistant","Assistant","OK")]
                            assert not p["tool_results"]
                            counters["checkpoints"]+=1
                            return {"revision":None}
                        raise AssertionError(name)
                    fault=["deny","user","timeout","shutdown"][i-96] if i>=96 else None
                    out=invoke(0,args,host,fault)
                    if fault:
                        assert out["status"]=="error" and not observed,out
                        counters["faults"]+=1
                        out=invoke(0,args,host)
                    assert out["status"]=="success" and len(observed)==(2 if i==0 else 1),out
                    assert observed[0]==observed[-1]
                    counters["ok"]+=1
                    req=observed[0]
                    def hook(r):
                        return invoke(1,{"event":{"event":"before_model","request":r}})["result"]
                    first=hook(req)
                    assert first["action"]=="model_context" and first["instructions"][-1]["text"]=="fixture"
                    rows=first["messages"][:]
                    offset=rows.index(history[i%2])+1
                    for j in (0,2):
                        row=rows.pop(offset)
                        mid=ident(f"{user}:{j}:opencode-instructions",True)
                        assert mid==row["id"] and len(row["parts"])==1
                        part=row["parts"][0]
                        assert part["part_id"]==ident(mid+":0",True)
                        assert part["scope"]=="request"
                        counters["instruction_ids"]+=2
                    assert rows==req["messages"]
                    second=hook(dict(req,messages=first["messages"]))
                    assert first==second
                    counters["hook"]+=2
                proc.stdin.close()
                assert proc.wait(timeout=10)==0
            finally:
                if proc.poll() is None:proc.kill()
        assert not (home/"network").exists()
    assert variants==set("89ab")
    raw=b"".join(result)
    print(prefix.name,seq,len(result),len(raw),sha256(raw).hexdigest(),dict(counters),flush=True)
    return raw

if __name__=="__main__":
    results=list(map(run,sys.argv[1:]))
    assert len(results)>=2 and all(result==results[0] for result in results)
