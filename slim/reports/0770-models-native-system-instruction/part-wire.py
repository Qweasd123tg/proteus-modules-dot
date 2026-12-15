"""Real installed OpenCode workflow/prompt; offline fake Core callbacks."""
from pathlib import Path
import hashlib,json,os,re,select,subprocess,sys,tempfile

PRELOAD=r"""
import {Socket} from 'node:net';
import {appendFileSync} from 'node:fs';
globalThis.fetch=Socket.prototype.connect=()=>{appendFileSync('unexpected','!');throw Error('offline fixture');};
"""
UUID4=re.compile(rb'\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b')
UUID5=re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')
KEY="opencode/synthetic"
PROJECTED="opencode/instruction_projection"
def row(id,role,text,metadata=None):
    return dict(id=id,role=role,phase=None,name=None,tool_call_id=None,metadata=metadata,
                parts=[dict(part_id="saved-"+id,provenance="user" if role=="User" else "model",scope="conversation",payload=dict(Text=dict(text=text)))])
def chunk(i):
    return dict(source="fixture:"+str(i),path="/fixture/"+str(i),content="проверка",render_mode="verbatim",score=None,metadata=None)
def part(part,kind):
    assert list(part)==["part_id","provenance","scope","payload"],part
    assert UUID5.fullmatch(part["part_id"]) and part["scope"]=="request" and part["provenance"]=="context_builder",part
    return part["payload"][kind]

def run(prefix):
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as data:
        root=Path(data);guard=root/"preload.mjs";guard.write_text(PRELOAD)
        work=root/"workspace";work.mkdir()
        env=dict(PATH=os.environ["PATH"],LANG="C.UTF-8",HOME=data,TZ="UTC",NODE_OPTIONS="--import="+guard.as_uri(),
                 XDG_CONFIG_HOME=data+"/cfg",XDG_DATA_HOME=data+"/data",XDG_STATE_HOME=data+"/state",XDG_CACHE_HOME=data+"/cache",
                 PROTEUS_OPENCODE_RUNTIME_DIR=data+"/runtime",OPENCODE_TEST_HOME=data)
        exports=[dict(slot=slot,module_id=mid,contract_version="v1",composition=composition,module_config={},host_features=[])
            for slot,mid,composition in [("workflow","opencode_loop","select_one"),("hook","opencode_prompt","ordered_many")]]
        frames=[];ident={};n=0;observed=[]
        with (root/"stderr").open("wb") as err,subprocess.Popen([prefix/"bin/proteus-opencode-module"],env=env,cwd=data,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**kw):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw)).encode()+b"\n");child.stdin.flush()
            def read():
                assert select.select([child.stdout],[],[],20)[0],(root/"stderr").read_text()[-430:]
                raw=child.stdout.readline()
                assert raw,(root/"stderr").read_text()[-430:]
                raw=raw.replace(data.encode(),b"<fixture>")
                frames.append(UUID4.sub(lambda m:ident.setdefault(m[0],f"<uuid{len(ident)}>".encode()),raw))
                return json.loads(raw)
            def invoke(i,method,body,callback=None,cancel_on=None):
                nonlocal n
                n+=1;rid="h:6:"+str(n)
                binding=exports[i]
                send(id=rid,method=method,params=dict(export={k:binding[k] for k in ("slot","module_id")},params=body,
                    lineage=dict(depth=0,root_invocation_id=rid,parent_invocation_id=None)))
                calls=[]
                while True:
                    reply=read()
                    if reply["id"]==rid:return reply,calls
                    m=reply["method"];p=reply["params"];assert p["invocation_id"]==rid
                    calls.append(m)
                    if m==cancel_on:
                        send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                    assert callable(callback)
                    send(id=reply["id"],result=callback(m,p["params"]))
            try:
                send(id="h:6:0",method="initialize",params=dict(component_id="part-fixture",protocol_version="proteus.component/v1",exports=exports))
                assert [x["module_id"] for x in read()["result"]["exports"]]==["opencode_loop","opencode_prompt"]
                for model in [dict(provider="opencode-go",model="deepseek-v4.1-flash"),
                              dict(provider="opencode",model="devstral-mini")]:
                    events=[dict(type="synthetic",text="Always scoped",metadata=dict(instruction=dict(paths=["AGENTS.md"]))),
                            dict(type="synthetic",text="Second scope",metadata=dict(instruction=dict(paths=["nested/AGENTS.md"])))]
                    inputs=[row("initial-user","User","inspect",{KEY:events}),
                            row("again","User","follow-up",{KEY:events[:1]})]
                    body=dict(model=model,messages=inputs,instructions=[dict(kind="System",text="fixture",priority=10)],tools=[])
                    def prompt(request):
                        out,calls=invoke(1,"hook.invoke",dict(event=dict(event="before_model",request=request)))
                        assert not calls,out
                        return out["result"]["result"]
                    projected=prompt(body)
                    assert projected["action"]=="model_context"
                    system=projected["instructions"][-1]
                    assert projected["instructions"][:-1]==body["instructions"]
                    assert list(system)==["kind","text","priority"] and system["kind"]=="System" and system["priority"]==100
                    assert system["text"]
                    synthetic=[r for r in projected["messages"] if r["metadata"] and PROJECTED in r["metadata"]]
                    assert len(synthetic)==2 and all(UUID5.fullmatch(r["id"]) for r in synthetic)
                    assert [part(r["parts"][0],"Text")["text"] for r in synthetic]==["Always scoped","Second scope"]
                    again=prompt(dict(body,messages=projected["messages"]))
                    assert again==projected
                    observed.append(([r["id"] for r in synthetic],[r["parts"][0]["part_id"] for r in synthetic]))
                    task=dict(cwd=str(work),text="inspect synthetic files")
                    history=[row("system","System","prior"),row("selected-user","User","inspect")]
                    result_row=row("toy-response","Assistant","done")
                    runtime=dict(instructions=body["instructions"],max_input_tokens=120000,model_ref=model,reasoning=dict(effort="high"))
                    for length,cancel in [(0,False),(1,False),(3,False),(3,True)]:
                        chunks=[chunk(i) for i in range(length)]
                        recorded=[]
                        def core(method,params):
                            if method=="host.context.build":return dict(chunks=chunks,token_estimate=None)
                            if method=="host.events.emit":return {}
                            if method=="host.context.prepare":
                                assert params["input"]["messages"]==history
                                return dict(output=dict(messages=history,changed=False),target=None)
                            if method=="host.tools.select":
                                assert params["request"]["phase"]=="opencode"
                                return dict(output=dict(tools=[],metadata=None),candidates=[])
                            if method=="host.model.stream.start":
                                observed_rows=params["request"]["messages"]
                                if length:
                                    assert observed_rows[0]==history[0] and observed_rows[-1]==history[-1]
                                    projected=observed_rows[1]
                                    assert projected["role"]=="User" and UUID5.fullmatch(projected["id"])
                                    assert [part(p,"Context")["chunk"] for p in projected["parts"]]==chunks
                                    recorded.append((projected["id"],[p["part_id"] for p in projected["parts"]]))
                                else:assert observed_rows==history
                                return dict(stream_id="fixture-stream")
                            if method=="host.model.stream.next":
                                return dict(type="response",response=dict(messages=[result_row],finish_reason="Stop",tool_calls=[],
                                            usage=dict(input_tokens=16,output_tokens=5)))
                            if method=="host.history.checkpoint":
                                assert params["history"]["new_messages"]==[result_row] and params["tool_results"]==[]
                                return dict(revision=None)
                            raise AssertionError(method)
                        out,calls=invoke(0,"run",dict(task=task,history=history,runtime=runtime),core,
                                         cancel_on="host.model.stream.start" if cancel else None)
                        result=out["result"]
                        if cancel:
                            assert result["status"]=="error" and "cancel" in result["failure"]["message"].lower(),result
                            assert "host.history.checkpoint" not in calls
                        else:
                            assert result["status"]=="success" and result["result"]["output"]["text"]=="done",result
                            assert result["result"]["new_messages"]==[result_row]
                            assert calls.count("host.history.checkpoint")==1
                        observed.append(recorded)
                child.stdin.close()
                assert child.wait(timeout=15)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"unexpected").exists() and not list(work.iterdir())
        raw=b"".join(frames)
        print(prefix.name,len(frames),len(raw),hashlib.sha256(raw).hexdigest(),flush=True)
        return raw,observed
if __name__=="__main__":
    trials=[run(p) for p in sys.argv[1:]]
    assert len(trials)>=2 and all(t==trials[0] for t in trials)
