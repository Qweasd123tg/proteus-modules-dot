"""The real installed Pi worker with an in-memory, offline SDK runtime fixture."""
from pathlib import Path
import json, os, select, subprocess, hashlib, re, sys, tempfile

UUID=re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b")
NATIVE="fixture-pi-model"; TOOL="fixture_lookup"
ARGS={"query":"привет /\n🙂","take":2,"labels":["A","",None],"flags":{"exact":False}}
PRELOAD=r"""
import {Socket} from 'node:net';
import {appendFileSync} from 'node:fs';
import assert from 'node:assert/strict';
globalThis.fetch=Socket.prototype.connect=()=>{appendFileSync('unexpected','network');throw Error('unexpected network');};
const {ModelRuntime}=await import(new URL('./dist/core/model-runtime.js',process.env.PI_PKG+'/'));
const provider=process.env.PI_PROVIDER;
const wanted=JSON.parse(process.env.PI_ARGS);
const model={id:'fixture-pi-model',provider,api:'openai-completions',reasoning:true,input:['text','image'],contextWindow:12000,maxTokens:1500};
ModelRuntime.create=async opts=>{
    assert.deepEqual(opts,{modelsPath:null,allowModelNetwork:false});
    return {
       getModel(impl,id){assert.equal(impl,provider);return id===model.id?model:undefined;},
       streamSimple(m,ctx,opts){
          assert.equal(m,model);
          const resume=ctx.messages.some(row=>row.role==='toolResult');
          const phase=resume?'resumed':'tool';
          assert.equal(opts.reasoning,'high');
          assert.equal(opts.sessionId,'fixture-session');
          assert.equal(opts.maxTokens,512);
          assert.equal(opts.temperature,provider==='opencode-go'?undefined:0.35);
          if(resume){
              const call=ctx.messages.find(row=>row.role==='assistant').content.find(item=>item.type==='toolCall');
              assert.deepEqual(call.arguments,wanted);
              assert.equal(call.name,'fixture_lookup');
              assert.equal(call.id,'native-call');
              const result=ctx.messages.find(row=>row.role==='toolResult');
              assert.equal(result.toolName,'fixture_lookup');
              assert.deepEqual(result.content,[{type:'text',text:'tool output'}]);
          }
          appendFileSync('observations',JSON.stringify({phase,model:m.id,provider,routing:opts.sessionId,reasoning:opts.reasoning})+'\n');
          const label=resume?'final':'working';
          const blank='\u0085\u00a0';
          const parts=[{type:'thinking',thinking:blank+'think',thinkingSignature:'signed+/='},
                       {type:'thinking',thinking:'opaque-text',redacted:true},
                       {type:'text',text:blank+label},
                       {type:'text',text:'\ufeffvisible'},
                       {type:'text',text:blank}];
          if(!resume)parts.push({type:'toolCall',id:'native-call',name:'fixture_lookup',arguments:wanted,
             sourceId:'native-v',raw_arguments:'metadata-only',surface:'vendor-kind'});
          const reply={role:'assistant',api:m.api,provider,model:m.id,timestamp:0,usage:{input:2,output:3,cacheRead:7,cacheWrite:13,reasoning:1},
            content:parts,stopReason:resume?'stop':'toolUse',endTurn:resume,responseId:'fixture-response'};
          return {
              async *[Symbol.asyncIterator](){
                 yield {type:'start'};
                 yield {type:'thinking_delta',contentIndex:0,delta:blank,partial:{content:parts}};
                 yield {type:'thinking_delta',contentIndex:0,delta:'think',partial:{content:parts}};
                 yield {type:'thinking_end',contentIndex:0};
                 yield {type:'thinking_delta',contentIndex:1,delta:parts[1].thinking,partial:{content:parts}};
                 yield {type:'thinking_end',contentIndex:1};
                 yield {type:'text_delta',contentIndex:2,delta:blank,partial:{content:parts}};
                 yield {type:'text_delta',contentIndex:2,delta:label,partial:{content:parts}};
                 yield {type:'text_end',contentIndex:2};
                 yield {type:'text_delta',contentIndex:3,delta:parts[3].text,partial:{content:parts}};
                 yield {type:'text_end',contentIndex:3};
                 yield {type:'text_delta',contentIndex:4,delta:blank,partial:{content:parts}};
                 yield {type:'text_end',contentIndex:4};
              },
              async result(){return reply;},
          };
       },
    };
};
"""
def raw_message(id,role,payload):
    return dict(id=id,role=role,parts=[dict(part_id=id+"-part",provenance="user" if role=="User" else "model",scope="conversation",payload=payload)],
                name=None,metadata=None,phase=None,tool_call_id=None)

def run(prefix,provider):
    prefix=Path(prefix).resolve()
    package=prefix/"share/pi-runtime/tool/pi-tools/node_modules/@earendil-works/pi-coding-agent"
    with tempfile.TemporaryDirectory() as data:
        root=Path(data); guard=root/"preload.mjs"; guard.write_text(PRELOAD)
        env=dict(PATH=os.environ["PATH"],LANG="C.UTF-8",HOME=data,TZ="UTC",PI_OFFLINE="1",NODE_OPTIONS="--import="+guard.as_uri(),
                 PI_CODING_AGENT_DIR=data+"/pi",XDG_CONFIG_HOME=data+"/cfg",XDG_DATA_HOME=data+"/data",XDG_STATE_HOME=data+"/state",
                 XDG_CACHE_HOME=data+"/cache",PI_PKG=package.as_uri(),PI_PROVIDER=provider,PI_ARGS=json.dumps(ARGS))
        export=dict(slot="model",module_id="pi_codex")
        manifest=dict(**export,contract_version="v1",composition="select_one",module_config=dict(implementation=provider),
                  host_features=["model.quota.v1"] if provider=="opencode-go" else [])
        seq=0;frames=[];ids={};events=0
        with (root/"stderr").open("wb") as err,subprocess.Popen([prefix/"bin/proteus-pi-module"],env=env,cwd=data,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**kw):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw)).encode()+b"\n");child.stdin.flush()
            def frame():
                assert select.select([child.stdout],[],[],30)[0],(root/"stderr").read_text()[-350:]
                raw=child.stdout.readline()
                assert raw,(root/"stderr").read_text()[-430:]
                frames.append(UUID.sub(lambda m:ids.setdefault(m[0],"<id"+str(len(ids))+">"),raw.decode()))
                return json.loads(raw)
            def call(method,body,refuse=False,cancel=False):
                nonlocal seq,events
                seq+=1; rid="h:3:"+str(seq); events0=[]
                send(id=rid,method=method,params=dict(export=export,params=body,
                    lineage=dict(depth=0,root_invocation_id=rid,parent_invocation_id=None)))
                while True:
                    m=frame()
                    if m["id"]==rid:return m,events0
                    assert m["params"]["invocation_id"]==rid and m["method"]=="host.model.emit"
                    event=m["params"]["params"];assert event["sequence"]==len(events0)
                    events0.append(event["event"]);events+=1
                    if cancel and len(events0)==1:
                        send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                    if refuse and len(events0)==2:send(id=m["id"],error={"code":-32000,"message":"fixture host refused"})
                    else: send(id=m["id"],result={})
            try:
                send(id="h:3:0",method="initialize",params=dict(component_id="pi-fixture",protocol_version="proteus.component/v1",exports=[manifest]))
                row=frame()["result"]["exports"][0]
                assert row["module_id"]=="pi_codex" and row["module_features"]==manifest["host_features"]
                ref=dict(provider="pi-selected",model=NATIVE)
                desc,emitted=call("describe",dict(model=ref))
                assert not emitted and desc["result"]["capabilities"]["supports_tools"]
                missing,emitted=call("describe",dict(model=dict(provider="pi-selected",model="other-model")))
                assert not emitted and "Pi model unavailable:" in missing["error"]["message"]
                user=raw_message("u","User",dict(Text=dict(text="local synthetic request")))
                request=dict(model=ref,operation="Complete",reasoning=dict(effort="high"),instructions=[],messages=[user],tools=[],
                    tool_choice="Auto",response_format="Text",sampling=dict(temperature=0.35,top_p=None),limits=dict(max_output_tokens=512),
                    cache=dict(cache_context=False,cache_instructions=False,routing_key="fixture-session"))
                for streaming in [False,True]:
                    response,emitted=call("stream",dict(request=request,stream=streaming))
                    result=response["result"]; term=result["terminal"]; assert term["kind"]=="response",result
                    r=term["response"]; assistant=r["messages"][0]
                    expected=dict(id="native-call",name=TOOL,args=ARGS,surface="function",raw_arguments=None)
                    assert r["tool_calls"]==[expected] and r["finish_reason"]=="ToolCalls" and not r["end_turn"]
                    assert assistant["parts"][5]["payload"]["ToolCall"]["call"]==expected
                    assert assistant["parts"][0]["payload"]["Reasoning"]["signature"]=="signed+/="
                    assert assistant["metadata"]["pi_native"]["parts"][5]==dict(sourceId="native-v",raw_arguments="metadata-only",surface="vendor-kind")
                    assert r["usage"]==dict(input_tokens=22,output_tokens=3,cached_input_tokens=7,cache_creation_input_tokens=13,reasoning_output_tokens=1)
                    assert result["event_count"]==len(emitted)==(3 if streaming else 0)
                    if streaming:
                        assert [list(event)[0] for event in emitted]==["ReasoningDelta","TextDelta","TextDelta"]
                        assert [next(iter(e.values()))["text"] for e in emitted]==["\u0085\u00a0think","\u0085\u00a0working","\n\ufeffvisible"]
                        assert "phase" not in emitted[0]["ReasoningDelta"] and emitted[1]["TextDelta"]["phase"] is None
                    assert assistant["parts"][1]["payload"]["Opaque"]["data"]["redacted"] is True
                    tool=raw_message("t","Tool",dict(ToolResult=dict(result=dict(call_id="native-call",ok=True,output="tool output",content=[],metadata=None))))
                    resumed,emitted=call("stream",dict(request=dict(request,messages=[user,assistant,tool]),stream=streaming))
                    r2=resumed["result"]["terminal"]["response"]; assert not r2["tool_calls"] and r2["finish_reason"]=="Stop" and r2["end_turn"]
                    assert r2["messages"][0]["parts"][2]["payload"]["Text"]["text"]=="\u0085\u00a0final"
                    assert resumed["result"]["event_count"]==len(emitted)==(3 if streaming else 0)
                bad,emitted=call("stream",dict(request=request,stream=True),True)
                assert len(emitted)==2 and bad["result"]["event_count"]==1
                assert bad["result"]["terminal"]["kind"]=="stream_error" and not bad["result"]["terminal"]["failure"]["completed_messages"]
                stopped,emitted=call("stream",dict(request=request,stream=True),cancel=True)
                assert len(emitted)==1 and stopped["result"]["event_count"]==0,stopped
                failure=stopped["result"]["terminal"]
                assert failure["kind"]=="stream_error" and failure["failure"]["kind"]=="interrupted",failure
                child.stdin.close()
                assert child.wait(timeout=12)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"unexpected").exists()
        observations=(root/"observations").read_bytes()
        assert [row["phase"] for row in map(json.loads,observations.splitlines())]==["tool","resumed","tool","resumed","tool","tool"]
        raw="".join(frames).encode()
        print(prefix.name,provider,"frames",len(frames),events,len(raw),hashlib.sha256(raw).hexdigest(),
              "observed",hashlib.sha256(observations).hexdigest(),flush=True)
        return raw,observations
if __name__=="__main__":
    assert len(sys.argv)>=3
    for provider in ("openai-codex","opencode-go"):
        results=[run(path,provider) for path in sys.argv[1:]]
        assert all(r==results[0] for r in results)
