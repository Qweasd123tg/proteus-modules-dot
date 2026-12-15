"""Installed adapter: local PNG file, native hook/SDK model, synthetic host and SSE."""
import base64, copy, hashlib, json, os, re, select, subprocess, sys, tempfile
from pathlib import Path

PNG="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgYGAAAAAEAAH2FzhVAAAAAElFTkSuQmCC"
URI="data:image/png;base64,"+PNG
MID="deepseek-v4.1-flash";KEY="synthetic-key-not-for-output"
UUID=re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b")
PRELOAD=r"""
import { Socket } from 'node:net';
import { appendFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { registerHooks } from 'node:module';
globalThis.__arch178Pre = messages => {
    const counts = { singleArray:0, singlePart:0, empty:0, multi:0 };
    for (const { content } of messages) {
        if (!Array.isArray(content)) counts.singlePart++;
        else if (content.length===1) counts.singleArray++;
        else if (content.length===0) counts.empty++;
        else counts.multi++;
    }
    appendFileSync('raw-message-shapes',JSON.stringify(counts)+'\n');
    return messages;
};
globalThis.__arch178Post = request => {
    if (!request.messages.every(row => Array.isArray(row.content))) throw Error('Native message not normalized');
    const data=JSON.stringify(request.messages).replaceAll(process.cwd(),"<temp>");
    appendFileSync('normalized-message-shapes',JSON.stringify({ rows:request.messages.length,
        digest:createHash('sha256').update(data).digest('hex') })+'\n');
    return request;
};
registerHooks({load(url,context,next) {
    const loaded=next(url,context);
    if (!url.endsWith('/model/opencode-provider/messages.mjs')) return loaded;
    const code=Buffer.from(loaded.source).toString();
    const pre='messages, tools: request.tools.map(toolDefinition),';
    const open='return LLM.request({';
    const close='    });\n}';
    if (code.split(pre).length!==2 || code.split(open).length!==2 || !code.trimEnd().endsWith(close))
        throw Error('Native OpenCode request shape witness not identifiable');
    return {...loaded,source:code.replace(pre,'messages: globalThis.__arch178Pre(messages), tools: request.tools.map(toolDefinition),')
        .replace(open,'return globalThis.__arch178Post(LLM.request({').trimEnd().slice(0,-close.length)+'    }));\n}\n'};
}});
Socket.prototype.connect = () => { appendFileSync('network','!'); throw Error('unexpected socket'); };
globalThis.fetch = async (input, init) => {
    const r = new Request(input, init);
    const body = await r.json();
    appendFileSync('requests', JSON.stringify({path:new URL(r.url).pathname, session:r.headers.get('x-opencode-session-id'), body})+'\n');
    const chunk=(delta, finish_reason)=>'data: '+JSON.stringify({id:'response',model:body.model,object:'chat.completion.chunk',
        choices:[{index:0,delta,finish_reason}]})+'\n\n';
    return new Response(chunk({role:'assistant',content:'synthetic response'},null)+chunk({},'stop')+'data: [DONE]\n\n',
                        {headers:{'Content-Type':'text/event-stream'}});
};
"""
SUMMARY="## Objective\n- Finish the task.\n\n## Work State\n### Completed\n- Read one image.\n\n## Next Move\n1. Continue the existing task."
def msg(i,r,payload):
    return dict(id=i,role=r,parts=[dict(part_id=i+"-1",provenance="model" if r=="Assistant" else "user",scope="conversation",payload=payload)],
                metadata=None,name=None,phase=None,tool_call_id=None)
def text(i,r,value):
    return msg(i,r,dict(Text=dict(text=value)))

def run(prefix, optimized=None):
    if optimized is None:optimized=Path(prefix).name.endswith('edit')
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        work=root/"workspace";work.mkdir();(work/".git").mkdir()
        (work/"pixel.png").write_bytes(base64.b64decode(PNG))
        (work/"note.txt").write_text("alpha\nbeta\n")
        preload=root/"preload.mjs";preload.write_text(PRELOAD)
        env=dict(HOME=temp,PATH=os.environ["PATH"],LANG="C.UTF-8",TZ="UTC",NODE_OPTIONS="--import="+preload.as_uri(),
                 XDG_CONFIG_HOME=temp+"/cfg",XDG_DATA_HOME=temp+"/data",XDG_CACHE_HOME=temp+"/cache",XDG_STATE_HOME=temp+"/state",
                 PROTEUS_OPENCODE_RUNTIME_DIR=temp+"/runtime",OPENCODE_TEST_HOME=temp)
        exports=[]
        for name,provider in [("go-local","opencode-go"),("zen-local","opencode")]:
            model=dict(id=MID,name="Fixture",modality=None,release_date="2026-01-01",modalities=dict(input=["text","image"],output=["text"]),
                       limit=dict(context=200000,output=8192),reasoning=True,reasoning_options=[dict(type="effort",values=["low","high"])],
                       tool_call=True,cost=dict(input=0,output=0))
            source=root/(name+".json")
            source.write_text(json.dumps({provider:dict(id=provider,name="Fixture",env=[],npm="@ai-sdk/openai-compatible",
                            api="http://127.0.0.1:1/"+provider+"/v1",models={MID:model})}))
            exports.append(dict(slot="model",module_id=name,composition="select_one",contract_version="v1",
                 module_config=dict(provider=provider,models_file=str(source),api_key=KEY),host_features=["model.catalog.v1"]))
        exports.extend([dict(slot="hook",module_id="opencode_compact",composition="ordered_many",contract_version="v1",module_config={},host_features=[]),
                        dict(slot="tool",module_id="opencode_tools",composition="ordered_many",contract_version="v1",module_config={},host_features=[])])
        frames=[];ident={};calls={}
        with (root/"stderr").open("wb") as err, subprocess.Popen([prefix/"bin/proteus-opencode-module"],env=env,cwd=root,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**kw):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw)).encode()+b"\n")
                child.stdin.flush()
            def read():
                assert select.select([child.stdout],[],[],30)[0],(root/"stderr").read_text()[-400:]
                raw=child.stdout.readline()
                assert raw and KEY.encode() not in raw,(root/"stderr").read_text()[-450:]
                frames.append(UUID.sub(lambda x:ident.setdefault(x[0],"<id"+str(len(ident))+">"),raw.decode().replace(temp,"<temp>")))
                return json.loads(raw)
            seq=0
            def invoke(index,method,params,callback=lambda *_:None,cancel=False):
                nonlocal seq
                seq+=1
                binding=exports[index]
                rid=f"h:8:{seq}"
                send(id=rid,method=method,params={"export":{k:binding[k] for k in ("slot","module_id")},
                     "lineage":dict(root_invocation_id=rid,parent_invocation_id=None,depth=0),"params":params})
                rows=[]
                while True:
                    result=read()
                    if result["id"]==rid:return result,rows
                    method,p=result["method"],result["params"]
                    assert p["invocation_id"]==rid
                    calls[method]=calls.get(method,0)+1
                    rows.append(method)
                    ack=callback(method,p["params"])
                    assert ack is not None,result
                    if cancel:
                        send(method="$/cancelRequest",params={"invocation_id":rid,"cause":"user"})
                    send(id=result["id"],result=ack)
            def read_file(name,n,with_agent=False):
                call=dict(id="call-"+str(n),name="read",args=dict(path=str(work/name)),raw_arguments=None,surface="function")
                attribution=dict(execution_id="execution",agent=dict(session_id="session") if with_agent else None)
                def metadata(method,p):
                    assert method=="host.conversation.read" and not p
                    return dict(message_id="host-selected",conversation=dict(messages=[]))
                res,rows=invoke(3,"invoke",dict(cwd=str(work),call=call,attribution=attribution),metadata)
                assert rows==(["host.conversation.read"] if with_agent else [])
                return call,res["result"]["result"]
            try:
                send(id="h:8:0",method="initialize",params=dict(component_id="attachment-fixture",protocol_version="proteus.component/v1",exports=exports))
                assert [x["module_id"] for x in read()["result"]["exports"]]==[x["module_id"] for x in exports]
                call,image=read_file("pixel.png",1,True)
                assert image["ok"] and image["content"]==[dict(type="image",mime_type="image/png",data=PNG)],image
                _,note=read_file("note.txt",2)
                assert note["ok"] and "beta" in note["output"] and not note["content"],note
                for i,path in enumerate(["missing.png"]):
                    _,bad=read_file(path,3+i)
                    assert not bad["ok"] and not bad["content"] and bad["error"],bad
                for index in [0,1]:
                    for ok in [True,False]:
                        result=dict(call_id=call["id"],ok=ok,output="leading",
                                    content=[dict(type="text",text="before"),*image["content"],dict(type="text",text="after")],
                                    error=None if ok else "partial read",metadata=None)
                        history=[text("top-system","System","FIXTURE_SYSTEM_ONLY"),text("developer","Developer","FIXTURE_DEVELOPER_ONLY"),
                                 text("task","User","Find the color"),msg("assistant","Assistant",dict(ToolCall=dict(call=call))),
                                 msg("tool","Tool",dict(ToolResult=dict(result=result))),text("latest","User","continue")]
                        history[3]["parts"][:0]=[
                            dict(part_id="a-text",provenance="model",scope="conversation",payload=dict(Text=dict(text="Observe the fixture first."))),
                            dict(part_id="a-inspect",provenance="model",scope="conversation",payload=dict(ReasoningSummary=dict(text="Choose the safe read."))),
                        ]
                        req=dict(model=dict(provider=exports[index]["module_id"],model=MID),operation="Complete",reasoning=dict(effort="high"),
                                 instructions=[dict(kind="System",text="fixture",priority=50)],tools=[
                                     dict(name="read",description="Fixture read",input_schema=dict(type="object",properties={"path":{"type":"string"}}),
                                          surface=dict(kind="function",output_schema=dict(type="object",properties={"data":{"type":"string"}}))),
                                     dict(name="look",description="Fixture secondary",input_schema=dict(type="object",properties={}),
                                          surface=dict(kind="workflow_function",output_schema=None)),
                                 ],messages=history,
                                 tool_choice="None",response_format="Text",sampling=dict(temperature=None,top_p=None),
                                 cache=dict(cache_context=False,cache_instructions=False,routing_key=None),
                                 limits=dict(max_input_tokens=200000,max_output_tokens=512),client_metadata=dict(session_id="image-session"))
                        packet=dict(event=dict(event="before_context",target=dict(revision=1),
                                  input=dict(request=req,messages=history,token_estimate=180000,window_tokens=200000,reason=None),
                                  output=dict(messages=history,changed=False,token_estimate=180000)))
                        def compact(method,args):
                            assert method=="host.model.complete"
                            req2=args["request"]
                            assert req2["model"]==req["model"] and req2["tools"]==[] and req2["tool_choice"]=="None"
                            canonical_instructions=req2["instructions"]
                            assert canonical_instructions and all(list(item)==["kind","text","priority"] and
                                item["kind"]=="System" and item["priority"]==100 and isinstance(item["text"],str)
                                for item in canonical_instructions),canonical_instructions
                            tools=[p["payload"]["ToolResult"]["result"] for m in req2["messages"] for p in m["parts"] if "ToolResult" in p["payload"]]
                            assert tools==[result],tools
                            roles=[m["role"] for m in req2["messages"]]
                            assert roles==["System","System","User","Assistant","Tool","User"],roles
                            chunks=req2["messages"][3]["parts"]
                            assert len(chunks)>=2 and "ToolCall" in chunks[-1]["payload"],chunks
                            assert any(p["payload"].get("Text",{}).get("text")=="Observe the fixture first." for p in chunks),chunks
                            assert all(list(p)==["part_id","provenance","scope","payload"] and
                                       p["scope"]=="conversation" and p["provenance"]=="runtime" for p in chunks),chunks
                            assert len({p["part_id"] for p in chunks})==len(chunks)
                            return dict(finish_reason="Stop",tool_calls=[],messages=[text("summary","Assistant",SUMMARY)])
                        good,rows=invoke(2,"hook.invoke",packet,compact)
                        assert rows==["host.model.complete"] and good["result"]["result"]["action"]=="context_preparation",(good,rows)
                        if ok:
                            bad=copy.deepcopy(packet)
                            bad["event"]["output"]["messages"][4]["parts"][0]["payload"]["ToolResult"]["result"]["content"][1]["mime_type"]="application/pdf"
                            error,rows=invoke(2,"hook.invoke",bad,compact)
                            assert not rows and "only text and inline images" in error["error"]["message"],error
                            unknown=copy.deepcopy(packet)
                            unknown["event"]["output"]["messages"][1]["role"]="FixtureUnknown"
                            error,rows=invoke(2,"hook.invoke",unknown,compact)
                            assert not rows and "Unsupported canonical role FixtureUnknown" in error["error"]["message"],error
                            canceled,rows=invoke(2,"hook.invoke",packet,compact,True)
                            assert rows==["host.model.complete"] and canceled["error"]["code"]==-32800,canceled
                        def emitted(method,args):
                            assert method=="host.model.emit" and "event" in args
                            return {}
                        model,rows=invoke(index,"stream",dict(request=req,stream=ok),emitted)
                        assert all(row=="host.model.emit" for row in rows) and bool(rows)==ok,(model,rows)
                        result=model["result"]
                        assert result["terminal"]["kind"]=="response",result
                        assert result["event_count"]==len(rows)
                        if ok:
                            json_block=dict(type="json",value=dict(order=[1,None,False],note="fixture"))
                            compact_json=copy.deepcopy(packet)
                            compact_json["event"]["output"]["messages"][4]["parts"][0]["payload"]["ToolResult"]["result"]["content"].insert(1,json_block)
                            rejected_json,rows=invoke(2,"hook.invoke",compact_json,compact)
                            assert not rows and "only text and inline images" in rejected_json["error"]["message"],rejected_json
                            model_json=copy.deepcopy(req)
                            block_list=model_json["messages"][4]["parts"][0]["payload"]["ToolResult"]["result"]["content"]
                            block_list.insert(1,json_block)
                            accepted_json,rows=invoke(index,"stream",dict(request=model_json,stream=False),emitted)
                            assert not rows and accepted_json["result"]["terminal"]["kind"]=="response",accepted_json
                            block_list[1]={"type":"unsupported-fixture"}
                            failed,rows=invoke(index,"stream",dict(request=model_json,stream=False),emitted)
                            assert not rows and failed["result"]["terminal"]["kind"]=="request_error",failed
                            bad_role=copy.deepcopy(req)
                            bad_role["messages"][1]["role"]="FixtureUnknown"
                            rejected,rows=invoke(index,"stream",dict(request=bad_role,stream=True),emitted)
                            assert not rows and rejected["result"]["terminal"]["kind"]=="request_error",rejected
                    long=copy.deepcopy(req)
                    long["messages"]=[dict(id="empty",role="User",parts=[],metadata=None,name=None,phase=None,tool_call_id=None)]
                    long["messages"].extend(text(f"long-{n}","Assistant" if n%2 else "User",f"Stable row {n:04d} π") for n in range(1024))
                    final=text("multi", "User", "left block")
                    final["parts"].append(dict(final["parts"][0],part_id="second",payload=dict(Text=dict(text="right block"))))
                    long["messages"].append(final)
                    probe,rows=invoke(index,"stream",dict(request=long,stream=True),emitted)
                    assert probe["result"]["terminal"]["kind"]=="response" and rows,probe
                    canceled,rows=invoke(index,"stream",dict(request=req,stream=True),emitted,True)
                    assert rows==["host.model.emit"],(canceled,rows)
                    if "result" in canceled:
                        assert canceled["result"]["terminal"]["failure"]["kind"]=="interrupted",canceled
                    else:assert canceled["error"]["code"]==-32800,canceled
                child.stdin.close()
                assert child.wait(timeout=20)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"network").exists()
        reads=(root/"requests").read_bytes().replace(temp.encode(),b"<temp>")
        rows=[json.loads(x) for x in reads.splitlines()]
        assert len(rows)==10 and KEY.encode() not in reads
        paths=["/opencode-go/v1/chat/completions"]*5+["/opencode/v1/chat/completions"]*5
        for i,row in enumerate(rows):
            assert row["path"]==paths[i] and row["session"]=="image-session"
            wire_message=row["body"]["messages"]
            assert wire_message[0]=={"role":"system","content":"fixture"}
            if i%5==3:
                payload=json.dumps(wire_message,ensure_ascii=False)
                assert all(item in payload for item in ["Stable row 0000 π","Stable row 1023 π","left block","right block"])
                continue
            assert wire_message[1]=={"role":"user","content":"<system-update>\nFIXTURE_SYSTEM_ONLY\n</system-update>\n<system-update>\nFIXTURE_DEVELOPER_ONLY\n</system-update>"},wire_message
            serialized=json.dumps(row["body"])
            assert URI in serialized,serialized
            tool=next(m for m in row["body"]["messages"] if m["role"]=="tool")
            if i%5 in (0,1):
                expect="leading\nbefore\n"+('{"order":[1,null,false],"note":"fixture"}\n' if i%5==1 else "")+"after"
                assert tool["content"]==expect,tool
                items=[item for message in row["body"]["messages"] if isinstance(message.get("content"),list)
                       for item in message["content"] if item["type"]=="image_url"]
                assert [item["image_url"]["url"] for item in items]==[URI],items
            else:
                err=json.loads(tool["content"])
                assert err["error"]=={"message":"partial read"} and err["content"][2]=={"type":"file","mime":"image/png","uri":URI},err
        raw="".join(frames).encode()
        counters=[json.loads(x) for x in (root/"raw-message-shapes").read_text().splitlines()]
        assert len(counters)==len(rows)
        total={k:sum(v[k] for v in counters) for k in counters[0]}
        assert total==dict(singleArray=0 if optimized else 2088,singlePart=2088 if optimized else 0,empty=2,multi=10),total
        observed=(root/"normalized-message-shapes").read_bytes()
        outputs=[json.loads(x) for x in observed.splitlines()]
        assert len(outputs)==10 and sum(v["rows"] for v in outputs)==2100
        print(prefix.name,"frames",len(frames),len(raw),hashlib.sha256(raw).hexdigest(),
              "fetch",len(rows),len(reads),hashlib.sha256(reads).hexdigest(),"sdk",len(outputs),hashlib.sha256(observed).hexdigest(),
              "singleton_arrays",total["singleArray"],"direct_parts",total["singlePart"],"empty",total["empty"],"multi",total["multi"],
              sorted(calls.items()),flush=True)
        return raw,reads,observed
if __name__=="__main__":
    traces=[run(s) for s in sys.argv[1:]]
    assert len(traces)>=2 and all(pair==traces[0] for pair in traces)
