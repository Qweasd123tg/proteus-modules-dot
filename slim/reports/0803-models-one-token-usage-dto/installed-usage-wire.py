"""Installed native model worker prefixes; deterministic usage in synthetic local SSE."""
from pathlib import Path
import hashlib,json,os,re,select,subprocess,sys,tempfile
UUID=re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b")
MID="deepseek-v4.1-flash"
KEY="synthetic-fixture-no-network"
PRELOAD=r"""
import { Socket } from 'node:net';
import { appendFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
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
    ModelRuntime.create=async config=>{
        if (config.modelsPath!==null || config.allowModelNetwork!==false) throw Error('unexpected Pi runtime authority');
        return {
            getModel: (provider,id)=>({
                id,name:'Fixture',provider,api:'openai-completions',baseUrl:'http://127.0.0.1:1/pi/'+provider+'/v1',
                input:['text'],cost:{input:0,output:0,cacheRead:0,cacheWrite:0},contextWindow:200000,maxTokens:8192,
                reasoning:false,compat:{supportsDeveloperRole:false,supportsReasoningEffort:false,
                    supportsStore:false,maxTokensField:'max_tokens'},
            }),
            streamSimple: (model,context,opts)=>streamSimple(model,context,{signal:opts.signal,apiKey:'synthetic-fixture-no-network',
                 fetch:globalThis.fetch,toolChoice:opts.toolChoice}),
        };
    };
}
"""
def run(prefix,package,provider):
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as data:
        root=Path(data);preload=root/'preload.mjs';preload.write_text(PRELOAD)
        env=dict(PATH=os.environ['PATH'],HOME=data,LANG='C.UTF-8',TZ="UTC",PI_OFFLINE='1',
                 NODE_OPTIONS='--import='+preload.as_uri(),PI_CODING_AGENT_DIR=data+'/pi',
                 PROTEUS_OPENCODE_RUNTIME_DIR=data+'/runtime',OPENCODE_TEST_HOME=data,
                 XDG_CONFIG_HOME=data+'/config',XDG_STATE_HOME=data+'/state',XDG_CACHE_HOME=data+'/cache',XDG_DATA_HOME=data+'/data')
        if package=="pi":
            model_id="pi_codex"
            config=dict(implementation=provider)
            env["PI_FIXTURE"]=str(prefix/'share/pi-runtime')
        else:
            model_id="fixture-"+provider
            file=root/'models.json'
            model=dict(id=MID,name="Fixture",modality=None,release_date="2026-01-01",modalities=dict(input=["text"],output=["text"]),
                       limit=dict(context=200000,output=8192),reasoning=False,tool_call=True,cost=dict(input=0,output=0))
            file.write_text(json.dumps({provider:dict(id=provider,name="Fixture",env=[],npm="@ai-sdk/openai-compatible",
                            api="http://127.0.0.1:1/"+provider+"/v1",models={MID:model})}))
            config=dict(provider=provider,models_file=str(file),api_key=KEY)
        ref=dict(slot="model",module_id=model_id)
        binding=dict(**ref,contract_version="v1",composition="select_one",module_config=config,host_features=[])
        req=dict(model=dict(provider=model_id,model=MID),operation="Complete",reasoning=dict(effort=None),instructions=[],tools=[],
                 messages=[dict(id="question",role="User",name=None,metadata=None,phase=None,tool_call_id=None,
                                parts=[dict(part_id="part",provenance="user",scope="conversation",payload={"Text":{"text":"fixture"}})])],
                 tool_choice="None",response_format="Text",sampling=dict(temperature=None,top_p=None),
                 cache=dict(cache_context=False,cache_instructions=False,routing_key=None),
                 limits=dict(max_input_tokens=200000,max_output_tokens=512),client_metadata=dict(session_id="ack-fixture"))
        seen=set(); ids={}; frames=[]; outcomes=[];seq=0
        with (root/"stderr").open("wb") as err, subprocess.Popen([prefix/"bin"/("proteus-"+package+"-module")],
                 env=env,cwd=data,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**obj):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**obj)).encode()+b"\n")
                child.stdin.flush()
            def frame():
                assert select.select([child.stdout],[],[],20)[0],(root/"stderr").read_text()[-500:]
                raw=child.stdout.readline()
                assert raw and KEY.encode() not in raw,(root/"stderr").read_text()[-640:]
                normalized=raw.decode().replace(data,"<fixture>")
                if package=="pi": # Native measured telemetry is not a sequence/event or version invariant.
                    normalized=re.sub(r'("(?:timestamp|durationMs)":)\d+(?=[,}])',r'\g<1>0',normalized)
                frames.append(UUID.sub(lambda m:ids.setdefault(m[0],f"<uuid{len(ids)}>"),normalized))
                return json.loads(raw)
            def start(stream,operation):
                nonlocal seq
                seq+=1; rid="h:31:"+str(seq)
                send(id=rid,method="stream",params=dict(export=ref,lineage=dict(depth=0,root_invocation_id=rid,parent_invocation_id=None),
                    params=dict(request=dict(req,operation=operation),stream=stream)))
                return rid
            def callback(rid,n,row):
                assert row["method"]=="host.model.emit" and row["params"]["invocation_id"]==rid,row
                packet=row["params"]["params"]
                assert list(packet)==["sequence","event"] and packet["sequence"]==n,row
                assert row["id"] not in seen;seen.add(row["id"])
                return list(packet["event"])[0]
            def invoke(stream=True,fail=None,cancel=None,operation="Complete",total=None):
                rid=start(stream,operation)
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
                    assert not kinds and terminal["kind"]==("stream_error" if package=="pi" else "request_error"),out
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
                child.stdin.close()
                assert child.wait(timeout=18)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"network").exists()
        requests=(root/"traffic").read_bytes()
        assert len(requests.splitlines())==len(outcomes)-1
        assert KEY.encode() not in requests
        data="".join(frames).encode()
        print(prefix.name,package,provider,'invokes',len(outcomes),'frames',len(frames),
              hashlib.sha256(data).hexdigest(),'requests',hashlib.sha256(requests).hexdigest(),flush=True)
        return data,outcomes,requests
if __name__=="__main__":
    first,second=sys.argv[1:]
    for package,profile in [('opencode','opencode-go'),('opencode','opencode'),('pi','opencode-go'),('pi','openai-codex')]:
        a=run(first,package,profile);b=run(second,package,profile)
        if a[0]!=b[0]:
            for x,y in zip(a[0].splitlines(),b[0].splitlines()):
                if x!=y:
                    print(x.decode(),'\n',y.decode(),file=sys.stderr)
                    break
        assert a==b
