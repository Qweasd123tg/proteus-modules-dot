"""Installed JS OpenCode worker: real adapter/SDK parser, synthetic host and in-memory SSE transport."""
from pathlib import Path
import copy, hashlib, json, os, re, select, subprocess, sys, tempfile

PRELOAD=r"""
import { registerHooks } from 'node:module';
import { Socket } from 'node:net';
import { appendFileSync } from 'node:fs';
Socket.prototype.connect = () => {appendFileSync('unexpected','!');throw Error('unexpected network');};
registerHooks({load(url, ctx, next){
    const mod=url.match(/\/model\/opencode-provider\/(messages|response|part-fields)\.mjs$/);
    if(mod) appendFileSync('loaded',mod[1]+'\n');
    return next(url,ctx);
}});
globalThis.fetch = async (input, init) => {
    const req = new Request(input,init);
    const body = await req.json();
    const session=req.headers.get('x-opencode-session-id');
    const path=new URL(req.url).pathname;
    appendFileSync('requests', JSON.stringify({session,path,body})+'\n');
    const prompt=JSON.stringify(body.messages);
    const items=[];
    function chunk(delta,finish_reason=null) {
        items.push('data: '+JSON.stringify({id:'fixture',model:body.model,object:'chat.completion.chunk',
            choices:[{index:0,delta,finish_reason}],...(finish_reason?{usage:{prompt_tokens:17,completion_tokens:9}}:{})})+'\n\n');
    }
    const blank='\u0085\u00a0';
    chunk({role:'assistant',reasoning_content:blank});
    chunk({reasoning_content:'reasoning'});
    chunk({content:blank});
    if (!prompt.includes('fixture-result')) {
        chunk({content:'working'});
        chunk({tool_calls:[{index:0,id:'call-0',type:'function',function:{name:'lookup',arguments:'{"term":'}}]});
        chunk({tool_calls:[{index:0,function:{arguments:'"canon"}'}}]});
        chunk({},'tool_calls');
    } else {
        chunk({content:'answer'});
        chunk({},'stop');
    }
    return new Response(items.join('')+'data: [DONE]\n\n',{headers:{'Content-Type':'text/event-stream'}});
};
"""
UUID=re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b')
MID="deepseek-v4.1-flash"; FAKE="synthetic-not-for-output"
PROVIDERS={"private-go":"opencode-go","personal-zen":"opencode"}
def catalog(provider):
    model=dict(id=MID,name="Synthetic",release_date="2026-01-01",modalities=dict(input=["text"],output=["text"]),
               limit=dict(context=128000,output=8192),reasoning=True,reasoning_options=[dict(type="effort",values=["low","high"])],
               tool_call=True,cost=dict(input=0,output=0))
    return {provider:dict(id=provider,name="Fixture",env=[],npm="@ai-sdk/openai-compatible",api="http://127.0.0.1:1/"+provider+"/v1",
                          models={MID:model})}
def message(role,payload):
    return dict(id="fixture-"+role,role=role,parts=[dict(payload=payload,part_id="part-"+role,provenance="user",scope="conversation")],
                metadata=None,name=None,phase=None,tool_call_id=None)
def trial(path):
    prefix=Path(path).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);pre=root/"preload.mjs"; pre.write_text(PRELOAD)
        env=dict(HOME=tmp,PATH=os.environ["PATH"],LANG="C.UTF-8",NODE_OPTIONS="--import="+pre.as_uri(),TZ="UTC",
                 XDG_CONFIG_HOME=tmp+"/cfg",XDG_DATA_HOME=tmp+"/data",XDG_CACHE_HOME=tmp+"/cache",XDG_STATE_HOME=tmp+"/state")
        exports=[]
        for name,provider in PROVIDERS.items():
            source=root/(provider+".json");source.write_text(json.dumps(catalog(provider)))
            exports.append(dict(slot="model",module_id=name,composition="select_one",contract_version="v1",
                  module_config=dict(provider=provider,models_file=str(source),api_key=FAKE),host_features=["model.catalog.v1"]))
        frames=[];ids={};events=0
        with (root/"err").open("wb") as err,subprocess.Popen([prefix/"bin/proteus-opencode-module"],env=env,cwd=root,
                                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**kw):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw)).encode()+b"\n");child.stdin.flush()
            def read():
                assert select.select([child.stdout],[],[],20)[0],(root/"err").read_text()[-320:]
                raw=child.stdout.readline()
                assert raw and FAKE.encode() not in raw and tmp.encode() not in raw,(root/"err").read_text()[-320:]
                frames.append(UUID.sub(lambda m:ids.setdefault(m[0],"<id"+str(len(ids))+">"),raw.decode()))
                return json.loads(raw)
            def call(name,r,stream,cancel=False):
                nonlocal events
                rid="h:3:"+str(len(frames))
                send(id=rid,method="stream",params={"export":{"slot":"model","module_id":name},
                    "params":dict(request=r,stream=stream),"lineage":dict(root_invocation_id=rid,parent_invocation_id=None,depth=0)})
                observed=[]
                while True:
                    f=read()
                    if f["id"]==rid:
                        result=f["result"]
                        assert result["event_count"]==(0 if cancel else len(observed)),result
                        return result["terminal"],observed
                    assert stream and f["method"]=="host.model.emit" and f["params"]["invocation_id"]==rid
                    params=f["params"]["params"]
                    assert params["sequence"]==len(observed)
                    observed.append(params["event"]);events+=1
                    if cancel and len(observed)==1:
                        send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                    send(id=f["id"],result={})
            try:
                send(id="h:3:0",method="initialize",params=dict(component_id="fixture",protocol_version="proteus.component/v1",exports=exports))
                assert [x["module_id"] for x in read()["result"]["exports"]]==list(PROVIDERS)
                assert not (root/"loaded").exists()
                for name,provider in PROVIDERS.items():
                    for streaming in (False,True):
                        user=message("User",dict(Text=dict(text="question")))
                        r=dict(model=dict(provider=name,model=MID),operation="Complete",reasoning=dict(effort="high"),
                            instructions=[dict(text="fixture-system")],tools=[
                                dict(name="lookup",description="synthetic",input_schema=dict(type="object",properties={"term":{"type":"string"}}),
                                     surface=dict(kind="workflow_function" if streaming else "function",
                                                  output_schema=dict(type="object",properties={"term":{"type":"string"}}))),
                                dict(name="second",description="second synthetic",input_schema=dict(type="object",properties={}),
                                     surface=dict(kind="function",output_schema=None)),
                            ],
                            messages=[user],sampling=dict(temperature=None,top_p=None),limits=dict(max_output_tokens=256),tool_choice="Auto",
                            response_format="Text",cache=dict(cache_instructions=False,cache_context=False,routing_key=None),
                            client_metadata=dict(session_id="session-"+name))
                        first,acks=call(name,r,streaming)
                        assert first["kind"]=="response",(first,(root/"err").read_text()[-240:])
                        reply=first["response"]
                        assert reply["finish_reason"]=="ToolCalls" and reply["tool_calls"][0]["args"]=={"term":"canon"},reply
                        assistant=reply["messages"][0]
                        if streaming:
                            assert acks[-1]==dict(Done=dict(finish_reason="ToolCalls"))
                            assert acks[-2]["MessageCompleted"]["message"]==assistant
                            reasons=[row["ReasoningDelta"] for row in acks if "ReasoningDelta" in row]
                            display=[row["TextDelta"] for row in acks if "TextDelta" in row]
                            assert [row["text"] for row in reasons]==["\u0085\u00a0reasoning"] and all("phase" not in row for row in reasons)
                            assert [row["text"] for row in display]==["\u0085\u00a0working"] and all(row["phase"] is None for row in display)
                        saved=assistant["metadata"]["opencode_native"]["parts"]
                        assert [p["type"] for p in saved]==["reasoning","text","tool-call"],saved
                        for p in saved:
                            assert set(p)<={"type","providerMetadata","namespace","providerExecuted"}
                            p.update(text="stale",name="stale",input={"term":"stale"},futureField="stale")
                        tool=message("Tool",dict(ToolResult=dict(result=dict(call_id="call-0",ok=True,output="fixture-result",content=[]))))
                        r["messages"]=[user,assistant,tool]
                        second,acks=call(name,r,streaming)
                        assert second["kind"]=="response" and second["response"]["finish_reason"]=="Stop",second
                        assert second["response"]["messages"][0]["parts"][-1]["payload"]["Text"]["text"]=="\u0085\u00a0answer"
                        if streaming:assert acks[-1]==dict(Done=dict(finish_reason="Stop"))
                        bad=copy.deepcopy(r)
                        bad["messages"][1]["metadata"]["opencode_native"]["parts"][0]["type"]="text"
                        error,acks=call(name,bad,streaming)
                        assert error["kind"]=="request_error" and not acks,error
                        unsupported=copy.deepcopy(r)
                        unsupported["tools"][0]["surface"]["kind"]="unsupported-fixture"
                        blocked,acks=call(name,unsupported,streaming)
                        assert blocked["kind"]=="request_error" and not acks,blocked
                        if streaming:
                            stopped,acks=call(name,dict(r,messages=[user]),True,cancel=True)
                            assert len(acks)==1 and stopped["kind"]=="stream_error" and stopped["failure"]["kind"]=="interrupted",stopped
                child.stdin.close()
                assert child.wait(timeout=15)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"unexpected").exists()
        loaded=(root/"loaded").read_text().splitlines()
        assert sorted(loaded)==sorted(["messages","response"]+(["part-fields"] if (prefix/"share/opencode-runtime/model/opencode-provider/part-fields.mjs").exists() else []))
        requests=(root/"requests").read_bytes()
        calls=[json.loads(x) for x in requests.splitlines()]
        assert len(calls)==10 and b"stale" not in requests and FAKE.encode() not in requests
        for i,req in enumerate(calls):
            name=list(PROVIDERS)[i//5]
            assert req["session"]=="session-"+name and req["path"]=="/"+PROVIDERS[name]+"/v1/chat/completions",(name,req["path"])
            tool_defs=req["body"]["tools"]
            assert [tool["function"]["name"] for tool in tool_defs]==["lookup","second"],tool_defs
            assert tool_defs[0]["function"]["description"]=="synthetic"
            assert tool_defs[0]["function"]["parameters"]=={"type":"object","properties":{"term":{"type":"string"}}},tool_defs
            rows=req["body"]["messages"]
            if i%5 in (1,3):
                call=next(m for m in rows if m["role"]=="assistant")["tool_calls"][0]
                assert call["function"]["name"]=="lookup" and json.loads(call["function"]["arguments"])=={"term":"canon"}
                assert rows[-1]["content"]=="fixture-result"
        data="".join(frames).encode()
        print(prefix.name,"frames",len(frames),events,len(data),hashlib.sha256(data).hexdigest(),"fetch",len(calls),len(requests),hashlib.sha256(requests).hexdigest(),flush=True)
        return data,requests
if __name__=="__main__":
    assert len(sys.argv)>=3
    trials=[trial(name) for name in sys.argv[1:]]
    assert all(row==trials[0] for row in trials[1:])
