"""Installed Pi workflow plus pinned SDK transcript ownership, with no external services."""
from pathlib import Path
import hashlib, json, os, re, select, subprocess, sys, tempfile
PRELOAD=r"""
import {Socket} from 'node:net';
import {appendFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
globalThis.__arch174Record = (input, output) => {
    const roles = input.map(m => m.role);
    const native = [...new Set(roles)].filter(r => !['system','user','assistant','toolResult'].includes(r));
    const shape = output.map(({timestamp, durationMs, ...message}) => ({...message,
        stamp:timestamp === 0 ? 0 : 'clock', duration:typeof durationMs === 'number' ? 'clock' : durationMs}));
    appendFileSync('sdk-workflow-context', JSON.stringify({
        same:input === output, received:input.length, emitted:output.length, native,
        system:output.filter(m=>m.role === 'system').length,
        tools:output.flatMap(m=>m.toolsAdded?.map(t=>t.name) ?? []),
        sha:createHash('sha256').update(JSON.stringify(shape).replaceAll(process.cwd(),"<fixture>")).digest('hex'),
        exotic:output.filter(m=>m.content?.some?.(b=>b.text?.includes('SDK FALLBACK MARKER')))
            .map(m=>({role:m.role,text:m.content[0].text})),
    })+'\n');
};
import {registerHooks} from 'node:module';
globalThis.__arch168Record = result => appendFileSync('sdk-tool-result', JSON.stringify(result)+'\n');
registerHooks({load(url, context, next) {
    const data = next(url, context);
    const local = url.match(/\/workflow\/pi-runtime\/([^/]+\.mjs)$/);
    if (local) appendFileSync('module-loads',local[1]+'\n');
    if (!url.includes('/@earendil-works/pi-agent-core/') || !url.endsWith('/dist/agent-loop.js')) return data;
    const source=Buffer.from(data.source).toString();
    const marker='updateEvents.push(Promise.resolve(onUpdate(partialResult)));\n        });';
    if (source.split(marker).length!==2) throw Error('Pi SDK witness not identifiable');
    const probe='const llmMessages = await config.convertToLlm(messages);';
    if (source.split(probe).length!==2) throw Error('Pi SDK conversion witness not identifiable');
    return {...data, source:source.replace(marker, marker+'\n        globalThis.__arch168Record(result);')
        .replace(probe,probe+'\n    globalThis.__arch174Record(messages,llmMessages);')};
}});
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
RESULT={"call_id":CALL["id"],"ok":True,"output":"trivial synthetic data","error":None,"content":[],
        "metadata":None}
PNG="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgYGAAAAAEAAH2FzhVAAAAAElFTkSuQmCC"
BLOCKS=[dict(type="text",text="after main"),dict(type="json",value={"a":False,"b":0}),
        dict(type="image",mime_type="image/png",data=PNG)]
def message(i,role,payload,meta=None):
    return dict(id=i,role=role,name=None,phase=None,tool_call_id=None,metadata=meta,
                parts=[dict(part_id="p-"+i,provenance="user" if role=="User" else "model",scope="conversation",payload=payload)])
def text(ident,role,data,meta=None):return message(ident,role,{"Text":{"text":data}},meta)
def run(prefix,provider,borrow=None):
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as data:
        root=Path(data)
        guard=root/"preload.mjs";guard.write_text(PRELOAD)
        work=root/"work";work.mkdir();(work/"fixture.txt").write_text("alpha\nbeta\n");(work/"AGENTS.md").write_text("Fixture workspace guidance.\n")
        env=dict(PATH=os.environ["PATH"],LANG="C.UTF-8",HOME=data,TZ="UTC",PI_OFFLINE="1",
                 NODE_OPTIONS="--import="+guard.as_uri(),PI_CODING_AGENT_DIR=data+"/pi",
                 XDG_CONFIG_HOME=data+"/cfg",XDG_DATA_HOME=data+"/data",XDG_STATE_HOME=data+"/state",XDG_CACHE_HOME=data+"/cache")
        export=dict(slot="workflow",module_id="pi_loop")
        manifest=dict(**export,contract_version="v1",composition="select_one",module_config=dict(catalog_provider=provider),host_features=[])
        tool_export=dict(slot="tool",module_id="pi_tools")
        tool_manifest=dict(**tool_export,contract_version="v1",composition="ordered_many",module_config={},host_features=[])
        context_export=dict(slot="context",module_id="pi_context")
        context_manifest=dict(**context_export,contract_version="v1",composition="select_one",module_config={},host_features=[])
        hook_export=dict(slot="hook",module_id="pi_compact")
        hook_manifest=dict(**hook_export,contract_version="v1",composition="ordered_many",module_config=dict(catalog_provider=provider),host_features=[])
        frames=[];ids={};cases=[];seq=0;sdk_results=[]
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
            def invoke(history_usage,answer_usage,anchor,cancel,stage,legacy=None,large=False,ack_revision=False):
                expected_metadata=[{"pi/details":{"source":"synthetic"},"pi/structured_content":{"row":1}},
                                   {"pi/details":False,"pi/structured_content":0},
                                   {"pi/details":0,"pi/structured_content":False},
                                   {"pi/details":None,"pi/structured_content":None},
                                   None][stage]
                payload=dict(RESULT,metadata=expected_metadata,content=BLOCKS if stage%2==0 else [])
                if not cancel:
                    projected=dict(content=[dict(type="text",text=payload["output"])])
                    if payload["content"]:
                        projected["content"].extend([dict(type="text",text="after main"),
                            dict(type="text",text='{"a":false,"b":0}'),dict(type="image",mimeType="image/png",data=PNG)])
                    if expected_metadata is not None:
                        projected["details"]=expected_metadata["pi/details"]
                        value=expected_metadata["pi/structured_content"]
                        if value is not None:projected["structuredContent"]=value
                    sdk_results.append(projected)
                nonlocal seq
                seq+=1;rid="h:4:"+str(seq)
                ref=dict(provider="selected-pi-profile",model="gpt-5.6-luna" if provider=="openai-codex" else "deepseek-v4.1-flash")
                task=dict(cwd=str(work),text="inspect the fixture")
                prior=[dict(kind="System",text="Pinned user-defined agenda",priority=11),
                       dict(kind="System",text="Second agenda",priority=189)]
                runtime=dict(model_ref=ref,instructions=prior,reasoning={"effort":"high"})
                if anchor is not None:runtime["model_context"]=[dict(kind="usage",last_tokens=anchor)]
                history=[text("past-user","User","Earlier question"),
                         text("past-answer","Assistant","Earlier answer",{"pi_usage":history_usage}),
                         text("current-user","User","Question about the fixture")]
                extras=[]
                for ident,role,value in [("legacy-system","System","Persisted system message"),
                                         ("legacy-developer","Developer","Persisted developer message")]:
                    extras.append(text(ident,role,value))
                if large:
                    for row in range(1024):
                        extras.append(text(f"long-{row}", "Assistant" if row%2 else "User", f"Earlier fragment {row}"))
                if legacy is not None:
                    legacy_header={"role":legacy, "summary":"SDK FALLBACK MARKER: π 🚀", "customType":"fixture",
                                   "command":"echo synthetic", "output":"SDK FALLBACK MARKER: only text",
                                   "excludeFromContext":legacy=="privateBash"}
                    if legacy=="privateBash":legacy_header["role"]="bashExecution"
                    extras.append(text("legacy-own","Assistant","SDK FALLBACK MARKER: fixture",
                                   {"pi_native":{"header":legacy_header,"parts":[{}]}}))
                history[-1:-1]=extras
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
                            assert p["request"]["messages"][-1]["parts"][0]["payload"]["ToolResult"]["result"]==payload
                        out={"stream_id":"fixture-"+str(sampled)}
                    elif call=="host.model.stream.next":
                        if cancel:send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                        reply=dict(
                            messages=[message("assistant-turn","Assistant",{"ToolCall":{"call":CALL}})] if sampled==1 else [text("assistant-final","Assistant","done")],
                            tool_calls=[CALL] if sampled==1 else [],finish_reason="ToolCalls" if sampled==1 else "Stop",
                            usage=answer_usage if sampled==1 else {"input_tokens":94,"output_tokens":17,"cache_creation_input_tokens":53},
                        )
                        out={"type":"response","response":reply}
                    elif call=="host.history.checkpoint":
                        tracked=p["tool_results"];out={"revision":None}
                        if ack_revision:
                            out=dict(revision=22,history=p["history"],messages=[*history,*p["history"]["new_messages"]])
                    elif call=="host.tools.execute":
                        assert p["call"]==CALL and tracked[0]["execution_call"]==CALL and done_tools==0
                        done_tools+=1;out=payload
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
                send(id="h:4:0",method="initialize",params=dict(component_id="pi-fixture",protocol_version="proteus.component/v1",exports=[manifest,tool_manifest,context_manifest,hook_manifest]))
                assert frame()["result"]["exports"][0]["module_id"]=="pi_loop"
                seq+=1
                read_id="h:4:"+str(seq)
                native_call=dict(CALL,id="fixture-read",args={"path":str(work/"fixture.txt")})
                send(id=read_id,method="invoke",params=dict(export=tool_export,params=dict(cwd=str(work),call=native_call),
                      lineage=dict(depth=0,root_invocation_id=read_id,parent_invocation_id=None)))
                read=frame()
                assert read["id"]==read_id and read["result"]["result"]["ok"],read
                item=read["result"]["result"]
                assert "alpha\nbeta" in item["output"] and list(item["metadata"])==["pi/details","pi/structured_content"],item
                assert item["call_id"]=="fixture-read",item
                def invoke_direct(target,method,body):
                    nonlocal seq
                    seq+=1
                    rid="h:4:"+str(seq)
                    send(id=rid,method=method,params=dict(export=target,params=body,
                      lineage=dict(depth=0,root_invocation_id=rid,parent_invocation_id=None)))
                    message=frame()
                    assert message["id"]==rid and "result" in message,message
                    return message["result"]["result"]
                context=invoke_direct(context_export,"build",dict(task=dict(cwd=str(work),text="local fixture")))
                assert any(item["path"]==str(work/"AGENTS.md") and item["content"]=="Fixture workspace guidance.\n"
                           for item in context["chunks"]),context
                mid="gpt-5.6-luna" if provider=="openai-codex" else "deepseek-v4.1-flash"
                request=dict(model=dict(provider="fixture-export",model=mid),reasoning=dict(effort="high"))
                prior=[text("compact-user","User","one existing row")]
                hook=invoke_direct(hook_export,"hook.invoke",dict(event=dict(event="before_context",
                     input=dict(request=request,token_estimate=12,messages=prior,reason="pi_before_sampling"),output=dict(messages=prior,changed=False))))
                assert hook=={"action":"continue"},hook
                for index,row in enumerate([*NUMBERS,NUMBERS[0]]):
                    cases.append(invoke(*row,cancel=False,stage=index,large=index==4,ack_revision=index==2))
                for role in ("custom","branchSummary","compactionSummary","bashExecution","privateBash","other"):
                    cases.append(invoke(*NUMBERS[0],cancel=False,stage=0,legacy=role))
                cases.append(invoke(*NUMBERS[0],cancel=True,stage=0))
                child.stdin.close()
                assert child.wait(timeout=12)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"forbidden-network").exists() and sorted(p.name for p in work.iterdir())==["AGENTS.md","fixture.txt"]
        assert (work/"fixture.txt").read_text()=="alpha\nbeta\n"
        sdk=(root/"sdk-tool-result").read_bytes()
        actual=[json.loads(line) for line in sdk.splitlines()]
        assert actual==sdk_results,(actual,sdk_results)
        data=b"".join(frames)
        imports=set((root/"module-loads").read_text().splitlines())
        facades=imports & {"upstream.mjs","sdk-context.mjs","sdk-loop.mjs"}
        expected_facades={"upstream.mjs"} if prefix.name.startswith("base") else (
            {"sdk-context.mjs","sdk-loop.mjs"} if prefix.name.startswith("latest") else set())
        assert facades==expected_facades,imports
        assert {"context.mjs","compaction.mjs","loop.mjs","tool-arguments.mjs"} <= imports
        observed=[json.loads(line) for line in (root/"sdk-workflow-context").read_text().splitlines()]
        assert len(observed)==23,observed
        counts={}
        for row in observed:
            same=row.pop("same")
            counts[same]=counts.get(same,0)+1
            native=row["native"]
            assert row["system"]>=3 and row["tools"]==["read"],row
            if same:assert not native and row["received"]==row["emitted"]
            if not native:assert row["received"]==row["emitted"] and not row["exotic"]
            elif native==["other"] or (native==["bashExecution"] and not row["exotic"]):
                assert row["received"]==row["emitted"]+1 and not row["exotic"]
            else:assert row["received"]==row["emitted"] and row["exotic"][0]["role"]=="user",row
        if borrow is None:borrow=prefix.name.endswith("edit")
        assert counts==({True:11,False:12} if borrow else {False:23}),counts
        assert sum(row["received"] for row in observed if not row["native"])==2135
        semantics=json.dumps(observed,separators=(",",":")).encode()
        print(prefix.name,provider,len(frames),len(data),hashlib.sha256(data).hexdigest(),
              "tools",len(actual),hashlib.sha256(sdk).hexdigest(),
              "context",len(observed),hashlib.sha256(semantics).hexdigest(),
              "borrow",counts.get(True,0),"fallback",sum(bool(v["native"]) for v in observed),
              "ordinary_rows",sum(row["received"] for row in observed if not row["native"]),
              flush=True)
        return data,cases,sdk,semantics
if __name__=="__main__":
    assert len(sys.argv)>=3
    for provider in ("openai-codex","opencode-go"):
        results=[run(path,provider) for path in sys.argv[1:]]
        assert all(r==results[0] for r in results)
