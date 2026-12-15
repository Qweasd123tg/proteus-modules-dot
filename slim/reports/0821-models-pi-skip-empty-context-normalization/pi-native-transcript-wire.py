"""Real Pi model slot and ModelRuntime normalization; synthetic prepare/transport only."""
from pathlib import Path
import hashlib,json,os,re,select,subprocess,sys,tempfile
UUID=re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b")
MID="deepseek-v4.1-flash"
KEY="synthetic-fixture-no-network"
PRELOAD=r"""
import { Socket } from 'node:net';
import { appendFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { registerHooks } from 'node:module';
globalThis.__arch172Norm = (incoming,messages)=>appendFileSync('normalizations',
    JSON.stringify({same:incoming.messages===messages, length:messages.length})+'\n');
registerHooks({load(url,ctx,next){
    const data=next(url,ctx);
    if(!url.includes('/@earendil-works/pi-ai/') || !url.endsWith('/dist/utils/transcript.js')) return data;
    const raw=Buffer.from(data.source).toString();
    const anchor='const messages = initialMessage ? [initialMessage, ...context.messages] : context.messages;';
    if(raw.split(anchor).length!==2) throw Error('normalization probe lost');
    return {...data,source:raw.replace(anchor,anchor+'\n    globalThis.__arch172Norm(context,messages);')};
}});
Socket.prototype.connect = () => { appendFileSync('network','!'); throw Error('unexpected socket'); };
globalThis.fetch = async (input, init) => {
    const r = new Request(input, init);
    const body = await r.json();
    const url = new URL(r.url);
    if (url.hostname !== '127.0.0.1') { appendFileSync('network','!'); throw Error('unexpected endpoint'); }
    appendFileSync('traffic', JSON.stringify({path:url.pathname, body})+'\n');
    const chunk=(delta, finish_reason, usage)=>'data: '+JSON.stringify({id:'response',model:body.model,object:'chat.completion.chunk',
        choices:[{index:0,delta,finish_reason}],...(usage?{usage}:{})})+'\n\n';
    const frames=chunk({role:'assistant',content:'alpha'},null)+chunk({content:' second'},null)+chunk({content:' third'},null)+
                 chunk({},'stop',{prompt_tokens:94,completion_tokens:41,total_tokens:135,
                      prompt_tokens_details:{cached_tokens:23,cache_write_tokens:11},
                      completion_tokens_details:{reasoning_tokens:9}})+'data: [DONE]\n\n';
    return new Response(frames,{headers:{'Content-Type':'text/event-stream'}});
};
if (process.env.PI_FIXTURE) {
    const base = pathToFileURL(process.env.PI_FIXTURE+'/tool/pi-tools/node_modules/');
    const {ModelRuntime}=await import(new URL('@earendil-works/pi-coding-agent/dist/core/model-runtime.js',base));
    const {streamSimple}=await import(new URL('@earendil-works/pi-ai/dist/api/openai-completions.js',base));
    const nativeCreate = ModelRuntime.create.bind(ModelRuntime);
    ModelRuntime.create=async config=>{
        if (config.modelsPath!==null || config.allowModelNetwork!==false) throw Error('unexpected Pi runtime authority');
        const runtime=await nativeCreate(config);
        // Keep actual ModelRuntime.streamSimple (including normalizeContext).
        // Only provider preparation and transport are replaced in this test.
        runtime.prepareRequest=async (selected,opts)=>({
            model:selected,options:opts,
            provider:{streamSimple(model,transcript,options) {
                const state = {id:model.id, provider:model.provider, transcript,
                    toolChoice:options.toolChoice??null, maxTokens:options.maxTokens??null,
                    reasoning:options.reasoning??null, sessionId:options.sessionId??null,
                    cacheRetention:options.cacheRetention??null};
                appendFileSync('transcripts', JSON.stringify(state)+'\n');
                return streamSimple({...model,api:'openai-completions',baseUrl:'http://127.0.0.1:1/pi/'+model.provider+'/v1',
                    input:['text','image'],compat:{supportsDeveloperRole:false,supportsReasoningEffort:false,
                      supportsStore:false,maxTokensField:'max_tokens'}},transcript,{signal:options.signal,
                    apiKey:'synthetic-fixture-no-network',fetch:globalThis.fetch,toolChoice:options.toolChoice});
            }},
        });
        return runtime;
    };

}
"""
def run(prefix,provider):
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as data:
        root=Path(data);preload=root/'preload.mjs';preload.write_text(PRELOAD)
        selected_model=MID if provider=="opencode-go" else "gpt-5.6-luna" 
        env=dict(PATH=os.environ['PATH'],HOME=data,LANG='C.UTF-8',TZ="UTC",PI_OFFLINE='1',
                 NODE_OPTIONS='--import='+preload.as_uri(),PI_CODING_AGENT_DIR=data+'/pi',
                 PROTEUS_OPENCODE_RUNTIME_DIR=data+'/runtime',OPENCODE_TEST_HOME=data,
                 XDG_CONFIG_HOME=data+'/config',XDG_STATE_HOME=data+'/state',XDG_CACHE_HOME=data+'/cache',XDG_DATA_HOME=data+'/data')
        model_id="pi_codex"
        config=dict(implementation=provider)
        env["PI_FIXTURE"]=str(prefix/'share/pi-runtime')
        ref=dict(slot="model",module_id=model_id)
        binding=dict(**ref,contract_version="v1",composition="select_one",module_config=config,host_features=[])
        req=dict(model=dict(provider=model_id,model=selected_model),operation="Complete",reasoning=dict(effort=None),instructions=[],tools=[],
                 messages=[dict(id="question",role="User",name=None,metadata=None,phase=None,tool_call_id=None,
                                parts=[dict(part_id="part",provenance="user",scope="conversation",payload={"Text":{"text":"fixture"}})])],
                 tool_choice="None",response_format="Text",sampling=dict(temperature=None,top_p=None),
                 cache=dict(cache_context=False,cache_instructions=False,routing_key=None),
                 limits=dict(max_input_tokens=200000,max_output_tokens=512),client_metadata=dict(session_id="ack-fixture"))
        seen=set(); ids={}; frames=[]; outcomes=[];seq=0
        with (root/"stderr").open("wb") as err, subprocess.Popen([prefix/"bin/proteus-pi-module"],
                 env=env,cwd=data,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**obj):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**obj)).encode()+b"\n")
                child.stdin.flush()
            def frame():
                assert select.select([child.stdout],[],[],20)[0],(root/"stderr").read_text()[-500:]
                raw=child.stdout.readline()
                assert raw and KEY.encode() not in raw,(root/"stderr").read_text()[-640:]
                normalized=raw.decode().replace(data,"<fixture>")
                # Native measured telemetry is not part of the comparison.
                normalized=re.sub(r'("(?:timestamp|durationMs)":)\d+(?=[,}])',r'\g<1>0',normalized)
                frames.append(UUID.sub(lambda m:ids.setdefault(m[0],f"<uuid{len(ids)}>"),normalized))
                return json.loads(raw)
            def start(stream,operation,body):
                nonlocal seq
                seq+=1; rid="h:31:"+str(seq)
                send(id=rid,method="stream",params=dict(export=ref,lineage=dict(depth=0,root_invocation_id=rid,parent_invocation_id=None),
                    params=dict(request=dict(body,operation=operation),stream=stream)))
                return rid
            def callback(rid,n,row):
                assert row["method"]=="host.model.emit" and row["params"]["invocation_id"]==rid,row
                packet=row["params"]["params"]
                assert list(packet)==["sequence","event"] and packet["sequence"]==n,row
                assert row["id"] not in seen;seen.add(row["id"])
                return list(packet["event"])[0]
            def invoke(stream=True,fail=None,cancel=None,operation="Complete",total=None,body=req):
                rid=start(stream,operation,body)
                kinds=[];acknowledged=0
                while True:
                    row=frame()
                    if row["id"]==rid:break
                    kind=callback(rid,len(kinds),row)
                    kinds.append(kind)
                    # With a callback outstanding no later callback/terminal may escape.
                    assert not select.select([child.stdout],[],[],0.012)[0],row
                    if acknowledged==cancel:
                        send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                        send(id=row["id"],result={"late":True})
                    elif acknowledged==fail:
                        send(id=row["id"],error=dict(code=-32001,message="synthetic ACK refusal"))
                    else:
                        send(id=row["id"],result=dict(accepted=True))
                        acknowledged+=1
                out=row["result"]
                assert out["event_count"]==acknowledged,(out,acknowledged,kinds)
                terminal=out["terminal"]
                if operation!="Complete":
                    assert not kinds and terminal["kind"]=="stream_error",out
                elif cancel is not None:
                    assert len(kinds)==cancel+1 and terminal["kind"]=="stream_error" and terminal["failure"]["kind"]=="interrupted",out
                elif fail is not None:
                    assert len(kinds)==fail+1 and terminal["kind"]=="stream_error" and terminal["failure"]["kind"]=="other",out
                else:
                    assert bool(kinds)==stream and terminal["kind"]=="response",out
                    assert "alpha second third" in json.dumps(terminal),out
                    usage=terminal["response"]["usage"]
                    assert list(usage)==["input_tokens","output_tokens","cached_input_tokens","cache_creation_input_tokens","reasoning_output_tokens"],out
                    assert list(usage.values())==[94,41,23,11,9],out
                    if stream: assert kinds.count("TextDelta")==3,kinds
                    if total is not None:assert acknowledged==total
                outcomes.append((stream,fail,cancel,operation,terminal["kind"],acknowledged,kinds))
                return acknowledged
            try:
                send(id="h:31:0",method="initialize",params=dict(component_id="ack-fixture",protocol_version="proteus.component/v1",exports=[binding]))
                assert frame()["result"]["exports"][0]["module_id"]==model_id
                count=invoke()
                invoke(stream=False)
                invoke(operation="Compact")
                for i in sorted({0,1,count-1}):
                    invoke(fail=i)
                    invoke(cancel=i)
                invoke(total=count)
                spec=dict(name="fixture_read",description="synthetic read",input_schema=dict(type="object",properties={"path":{"type":"string"}}),
                          surface=dict(kind="function",strict=True),metadata={"pi/constrained_sampling":{"type":"json_schema","strict":"prefer"}})
                def row(index,role,value):
                    return dict(id=str(index),role=role,name=None,metadata=None,phase=None,tool_call_id=None,
                         parts=[dict(part_id="p"+str(index),provenance="user",scope="conversation",payload={"Text":{"text":value}})])
                instructions=[dict(kind="System",text="fixture instruction one",priority=20),
                              dict(kind="System",text="fixture instruction two",priority=60)]
                invoke(stream=False,body=dict(req,messages=[]))
                invoke(stream=False,body=dict(req,instructions=instructions,messages=[]))
                invoke(stream=False,body=dict(req,tools=[spec],tool_choice="Auto",messages=[]))
                invoke(stream=False,body=dict(req,tools=[spec],tool_choice="Auto",instructions=instructions,
                    messages=[row(1,"System","saved system"),row(2,"Developer","saved dev"),
                              row(3,"User","current question")]))
                invoke(stream=False,body=dict(req,instructions=instructions,
                    messages=[row(i,"User" if i%2 else "Assistant",f"fixture row {i}") for i in range(1,513)]))
                child.stdin.close()
                assert child.wait(timeout=18)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"network").exists()
        requests=(root/"traffic").read_bytes()
        assert len(requests.splitlines())==len(outcomes)-1
        assert KEY.encode() not in requests
        transcript=(root/"transcripts").read_bytes()
        normalized=[json.loads(line) for line in (root/"normalizations").read_bytes().splitlines()]
        states=[json.loads(line) for line in transcript.splitlines()]
        assert len(states)==len(outcomes)-1 and len(states)==14
        assert all(x["id"]==selected_model and x["provider"]==provider and x["maxTokens"]==512
                   and x["cacheRetention"]=="none" for x in states),states[-1]["id"]
        assert states[-5]["transcript"]["messages"]==[]
        lead=states[-4]["transcript"]["messages"][0]
        assert lead==dict(role="system",content="fixture instruction one\n\nfixture instruction two",timestamp=0),lead
        lead_tools=states[-3]["transcript"]["messages"][0]
        assert lead_tools["content"]=="" and lead_tools["toolsAdded"][0]["name"]=="fixture_read"
        assert [m["role"] for m in states[-2]["transcript"]["messages"]]==["system","system","system","user"]
        assert len(states[-1]["transcript"]["messages"])==513
        counts=1 if prefix.name.endswith("edit") else 2
        assert len(normalized)==counts*len(states) and all(n["same"] for n in normalized),(counts,normalized)
        expected=[dict(same=True,length=len(row["transcript"]["messages"])) for row in states for _ in range(counts)]
        assert normalized==expected
        data="".join(frames).encode()
        print(prefix.name,provider,'invokes',len(outcomes),'frames',len(frames),
              hashlib.sha256(data).hexdigest(),'requests',hashlib.sha256(requests).hexdigest(),
              "transcripts",hashlib.sha256(transcript).hexdigest(),"normalizers",len(normalized),flush=True)
        return data,outcomes,requests,transcript
if __name__=="__main__":
    first,second=sys.argv[1:]
    for profile in ('opencode-go','openai-codex'):
        a=run(first,profile);b=run(second,profile)
        if a[0]!=b[0]:
            for x,y in zip(a[0].splitlines(),b[0].splitlines()):
                if x!=y:
                    print(x.decode(),'\n',y.decode(),file=sys.stderr)
                    break
        assert a==b
