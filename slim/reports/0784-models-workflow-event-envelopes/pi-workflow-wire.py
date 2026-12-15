"""Installed Pi workflow wire: fake model and fake harmless tool, no external IO."""
from pathlib import Path
import hashlib, json, os, re, select, subprocess, sys, tempfile
PRELOAD=r"""
import {Socket} from 'node:net';
import {appendFileSync} from 'node:fs';
globalThis.fetch=Socket.prototype.connect=()=>{appendFileSync('forbidden-network','!');throw Error('unexpected network');};
"""
UUID=re.compile(rb'\b[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b')
NUMBERS=[
    ({"input_tokens":150,"output_tokens":23,"cached_input_tokens":48,"cache_creation_input_tokens":42,"reasoning_output_tokens":0},
     {"input_tokens":217,"output_tokens":71,"cached_input_tokens":78,"cache_creation_input_tokens":64,"reasoning_output_tokens":36},None),
    ({"input_tokens":7300,"output_tokens":217,"cached_input_tokens":0,"cache_creation_input_tokens":None,"reasoning_output_tokens":None},
     {"input_tokens":1700,"output_tokens":19,"cached_input_tokens":1231,"cache_creation_input_tokens":4},None),
    ({"input_tokens":150,"output_tokens":23,"cached_input_tokens":30,"cache_creation_input_tokens":51},
     None,342),
    ({}, {"input_tokens":0,"output_tokens":0,"cached_input_tokens":0,"cache_creation_input_tokens":0,"reasoning_output_tokens":0},None),
]
TOOL={"name":"read","description":"Synthesized static text",
      "input_schema":{"type":"object","properties":{"path":{"type":"string"}},"required":["path"]}}
ARGS={"path":"fixture-only"}
CALL={"id":"lookup-one","name":"read","args":ARGS,"surface":"function","raw_arguments":None}
RESULT={"call_id":CALL["id"],"ok":True,"output":"trivial synthetic data","error":None,"content":[],"metadata":None}
def message(i,role,payload,meta=None):
    return dict(id=i,role=role,name=None,phase=None,tool_call_id=None,metadata=meta,
                parts=[dict(part_id="p-"+i,provenance="user" if role=="User" else "model",scope="conversation",payload=payload)])
def text(ident,role,data,meta=None):return message(ident,role,{"Text":{"text":data}},meta)
def run(prefix,provider):
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as data:
        root=Path(data)
        guard=root/"preload.mjs";guard.write_text(PRELOAD)
        work=root/"work";work.mkdir()
        env=dict(PATH=os.environ["PATH"],LANG="C.UTF-8",HOME=data,TZ="UTC",PI_OFFLINE="1",
                 NODE_OPTIONS="--import="+guard.as_uri(),PI_CODING_AGENT_DIR=data+"/pi",
                 XDG_CONFIG_HOME=data+"/cfg",XDG_DATA_HOME=data+"/data",XDG_STATE_HOME=data+"/state",XDG_CACHE_HOME=data+"/cache")
        export=dict(slot="workflow",module_id="pi_loop")
        manifest=dict(**export,contract_version="v1",composition="select_one",module_config=dict(catalog_provider=provider),host_features=[])
        frames=[];ids={};cases=[];seq=0
        with (root/"stderr").open("wb") as err, subprocess.Popen([prefix/"bin/proteus-pi-module"],env=env,cwd=data,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**kw):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw)).encode()+b"\n");child.stdin.flush()
            def frame():
                assert select.select([child.stdout],[],[],20)[0],(root/"stderr").read_text()[-350:]
                raw=child.stdout.readline()
                assert raw,(root/"stderr").read_text()[-430:]
                frames.append(UUID.sub(lambda m:ids.setdefault(m[0],f"<uuid{len(ids)}>".encode()),raw.replace(data.encode(),b"<fixture>")))
                return json.loads(raw)
            def invoke(history_usage,answer_usage,anchor,cancel):
                nonlocal seq
                seq+=1;rid="h:4:"+str(seq)
                ref=dict(provider="selected-pi-profile",model="gpt-5.6-luna")
                task=dict(cwd=str(work),text="inspect the fixture")
                prior=[dict(kind="System",text="Pinned user-defined agenda",priority=11),
                       dict(kind="System",text="Second agenda",priority=189)]
                runtime=dict(model_ref=ref,instructions=prior,reasoning={"effort":"high"})
                if anchor is not None:runtime["model_context"]=[dict(kind="usage",last_tokens=anchor)]
                history=[text("past-user","User","Earlier question"),
                         text("past-answer","Assistant","Earlier answer",{"pi_usage":history_usage}),
                         text("current-user","User","Question about the fixture")]
                send(id=rid,method="run",params=dict(export=export,params=dict(task=task,history=history,runtime=runtime),
                                                    lineage=dict(depth=0,root_invocation_id=rid,parent_invocation_id=None)))
                done_tools=0;sampled=0;prepared=[];tracked=[];emitted=[]
                while True:
                    m=frame()
                    if m["id"]==rid:break
                    call=m["method"];p=m["params"]["params"];assert m["params"]["invocation_id"]==rid
                    if call=="host.context.build":out={"chunks":[],"token_estimate":None}
                    elif call=="host.tools.select":out={"output":{"tools":[TOOL]},"candidates":[{"name":"read","safety":"ReadOnly"}]}
                    elif call=="host.context.prepare":
                        row=p["input"];assert row["request"]["model"]==ref
                        prepared.append(row["token_estimate"])
                        out={"output":{"messages":row["messages"],"changed":False},"target":None}
                    elif call=="host.model.stream.start":
                        assert p["request"]["model"]==ref and p["request"]["messages"][1]["metadata"]==history[1]["metadata"]
                        instructions=p["request"]["instructions"]
                        assert instructions[:-1]==prior and instructions[-1]["kind"]=="System"
                        assert list(instructions[-1])==["kind","text","priority"] and instructions[-1]["priority"]==100
                        assert "coding assistant" in instructions[-1]["text"]
                        sampled+=1
                        if sampled==2:
                            assert p["request"]["messages"][-1]["parts"][0]["payload"]["ToolResult"]["result"]==RESULT
                        out={"stream_id":"fixture-"+str(sampled)}
                    elif call=="host.model.stream.next":
                        if cancel:send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                        reply=dict(
                            messages=[message("assistant-turn","Assistant",{"ToolCall":{"call":CALL}})] if sampled==1 else [text("assistant-final","Assistant","done")],
                            tool_calls=[CALL] if sampled==1 else [],finish_reason="ToolCalls" if sampled==1 else "Stop",
                            usage=answer_usage if sampled==1 else {"input_tokens":94,"output_tokens":17,"cache_creation_input_tokens":53},
                        )
                        out={"type":"response","response":reply}
                    elif call=="host.history.checkpoint":tracked=p["tool_results"];out={"revision":None}
                    elif call=="host.tools.execute":
                        assert p["call"]==CALL and tracked[0]["execution_call"]==CALL and done_tools==0
                        done_tools+=1;out=RESULT
                    elif call=="host.events.emit":
                        event=p["event"]
                        if "TaskReceived" in event:assert event["TaskReceived"]==dict(task=task)
                        if "ContextBuilt" in event:assert event["ContextBuilt"]==dict(chunks=0,token_estimate=None)
                        if "ModelResponseReceived" in event:
                            assert event["ModelResponseReceived"]==dict(finish_reason="ToolCalls" if sampled==1 else "Stop")
                        if "TurnFinished" in event:assert event["TurnFinished"]["output"]["text"]=="done"
                        emitted.extend(event)
                        out={}
                    else:raise AssertionError(call)
                    send(id=m["id"],result=out)
                terminal=m.get("result")
                if cancel:
                    assert terminal["status"]=="error" and "cancel" in terminal["failure"]["message"].lower(),m
                    assert done_tools==0 and sampled==1 and len(prepared)==1 and not tracked
                else:
                    assert terminal["status"]=="success" and terminal["result"]["output"]["text"]=="done",m
                    assert done_tools==1 and sampled==2 and len(prepared)==2
                    assert emitted.count("ModelResponseReceived")==2
                    assert emitted[:2]==["TaskReceived","ContextBuilt"] and emitted[-1]=="TurnFinished"
                    assert [x["role"] for x in terminal["result"]["new_messages"]]==["Assistant","Tool","Assistant"]
                if anchor is not None:assert prepared[0]>=anchor
                elif history_usage and history_usage.get("input_tokens",0):
                    assert prepared[0]>=history_usage["input_tokens"]+history_usage["output_tokens"]
                if not cancel and answer_usage and answer_usage.get("input_tokens"):
                    assert prepared[1]>=answer_usage["input_tokens"]+answer_usage["output_tokens"]
                return prepared
            try:
                send(id="h:4:0",method="initialize",params=dict(component_id="pi-fixture",protocol_version="proteus.component/v1",exports=[manifest]))
                assert frame()["result"]["exports"][0]["module_id"]=="pi_loop"
                for row in NUMBERS:
                    cases.append(invoke(*row,cancel=False))
                cases.append(invoke(*NUMBERS[0],cancel=True))
                child.stdin.close()
                assert child.wait(timeout=12)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"forbidden-network").exists() and not list(work.iterdir())
        data=b"".join(frames)
        print(prefix.name,provider,len(frames),len(data),hashlib.sha256(data).hexdigest(),cases,flush=True)
        return data,cases
if __name__=="__main__":
    assert len(sys.argv)>=3
    for provider in ("openai-codex","opencode-go"):
        results=[run(path,provider) for path in sys.argv[1:]]
        assert all(r==results[0] for r in results)
