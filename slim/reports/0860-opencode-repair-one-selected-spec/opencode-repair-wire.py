"""Actual installed worker + native SessionStep and InputRepair, synthetic Core only."""
from pathlib import Path
import hashlib,json,os,re,select,subprocess,sys,tempfile
UUID4=re.compile(rb'\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b')
PRELOAD=Path(__file__).with_name("repair-preload.mjs").read_text()
PROVIDERS=[dict(provider="opencode-go",model="deepseek-v4.1-flash"),dict(provider="opencode",model="devstral-mini")]
SCHEMA=dict(type="object",required=[],properties={"n":dict(type="integer"),"flag":dict(type="boolean"),"skip":dict(type="string")},additionalProperties=False)
def spec(name):
    return dict(name=name,description="local fixture "+name,input_schema=SCHEMA,
                surface=dict(kind="function",strict=False,output_schema=None),
                safety="ReadOnly",supports_parallel_tool_calls=False,timeout_ms=1000,metadata={})
def tool(id,name,args,raw=None):
    return dict(id=id,name=name,args=args,surface="function",raw_arguments=raw)
def row(id,role,*payloads):
    return dict(id=id,role=role,phase=None,name=None,tool_call_id=None,metadata=None,
                parts=[dict(part_id=f"{id}-p{i}",scope="conversation",provenance="user" if role=="User" else "model",payload=p)
                       for i,p in enumerate(payloads)])
def response(calls):
    r=([row("fixture-assistant","Assistant",*[dict(ToolCall=dict(call=c)) for c in calls])] if calls
       else [row("fixture-answer","Assistant",dict(Text=dict(text="done")))])
    return dict(type="response",response=dict(messages=r,tool_calls=calls,
        finish_reason="ToolCalls" if calls else "Stop",usage=dict(input_tokens=141,output_tokens=13)))
def run(prefix):
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);work=root/"work";work.mkdir()
        guard=root/"guard.mjs";guard.write_text(PRELOAD)
        env=dict(PATH=os.environ["PATH"],LANG="C.UTF-8",HOME=tmp,TZ="UTC",NODE_OPTIONS="--import="+guard.as_uri(),
                 XDG_CONFIG_HOME=tmp+"/cfg",XDG_DATA_HOME=tmp+"/data",XDG_STATE_HOME=tmp+"/state",XDG_CACHE_HOME=tmp+"/cache",
                 PROTEUS_OPENCODE_RUNTIME_DIR=tmp+"/runtime",OPENCODE_TEST_HOME=tmp)
        export=dict(slot="workflow",module_id="opencode_loop")
        manifest=dict(**export,contract_version="v1",composition="select_one",module_config={},host_features=[])
        seq=0;frames=[];ids={};observed=[]
        with (root/"stderr").open("wb") as err, subprocess.Popen([prefix/"bin/proteus-opencode-module"],env=env,cwd=tmp,
             stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**kw):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw),ensure_ascii=False).encode()+b"\n")
                child.stdin.flush()
            def frame():
                assert select.select([child.stdout],[],[],20)[0],(root/"stderr").read_text()[-500:]
                raw=child.stdout.readline()
                assert raw,(root/"stderr").read_text()[-500:]
                frames.append(UUID4.sub(lambda m:ids.setdefault(m[0],f"<uuid{len(ids)}>".encode()),raw.replace(tmp.encode(),b"<fixture>")))
                return json.loads(raw)
            def invoke(model,mode):
                nonlocal seq
                seq+=1;rid=f"h:12:{seq}";sampled=0
                allow,executed,checkpoints,events=[],[],[],[]
                huge=[spec(f"irrelevant_{i:03d}") for i in range(95)]
                specs=huge+[spec("inspect_data")] if mode in ("good","cancel","refuse","broken-json") else [spec("inspect_data"),spec("execute")]
                calls=[
                    tool("a","inspect_data",dict(n="4",flag="false",skip=None,other=3)),
                    tool("b","inspect_data",dict(wrong=123),'{"n":"19","flag":"true","skip":{}}'),
                    tool("c","inspect_data",dict(n=-1,flag=True,skip="Юникод")),
                ]
                expected={
                    "a":dict(n=4,flag=False),"b":dict(n=19,flag=True),"c":dict(n=-1,flag=True,skip="Юникод"),
                    "missing":dict(n="2",skip=None),"execute":dict(n="3",skip=None),
                }
                if mode=="broken-json":calls=[tool("broken","inspect_data",dict(n=0),"{")]
                elif mode=="missing":calls=[tool("missing","not_selected",expected["missing"])]
                elif mode=="execute":calls=[tool("execute","execute",expected["execute"])]
                history=[row("fixture-user","User",dict(Text=dict(text="repair locally")))]
                task=dict(cwd=str(work),text="repair locally",source="fixture")
                runtime=dict(model_ref=model,instructions=[],reasoning=dict(effort="high"),max_input_tokens=160000,
                             execution_id=f"local-{seq}", conversation=dict(session_id=f"conversation-{seq}"))
                send(id=rid,method="run",params=dict(export=export,params=dict(task=task,history=history,runtime=runtime),
                    lineage=dict(depth=0,root_invocation_id=rid,parent_invocation_id=None)))
                while True:
                    m=frame()
                    if m["id"]==rid:break
                    method=m["method"];p=m["params"]["params"];assert m["params"]["invocation_id"]==rid
                    if method=="host.context.build":out={"chunks":[],"token_estimate":None}
                    elif method=="host.tools.select":out={"output":{"tools":specs},"candidates":[{"name":s["name"],"safety":"ReadOnly"} for s in specs]}
                    elif method=="host.context.prepare":
                        assert p["input"]["request"]["model"]==model
                        out={"output":{"messages":p["input"]["messages"],"changed":False},"target":None}
                    elif method=="host.model.stream.start":
                        assert p["request"]["model"]==model
                        sampled+=1;out={"stream_id":f"fixture-{sampled}"}
                    elif method=="host.model.stream.next":out=response(calls if sampled==1 else [])
                    elif method=="host.history.checkpoint":
                        checkpoints.append(p)
                        for b in p["tool_results"]:
                            c=b["execution_call"];assert c["args"]==expected[c["id"]],c
                            assert json.loads(c["raw_arguments"])==c["args"]
                            assert c["surface"]=="function" and b["call_id"]==c["id"]
                            allow.append(c)
                        if p["tool_results"] and mode in ("missing","execute","refuse"):
                            send(id=m["id"],error=dict(code=-32003,message="fixture checkpoint refused"))
                            continue
                        if p["tool_results"] and mode=="cancel":
                            send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                        out={"revision":None}
                    elif method=="host.tools.execute":
                        c=p["call"]; assert len(allow)==len(calls),allow
                        assert c in allow and mode=="good", (mode,c)
                        executed.append(c["id"])
                        out=dict(call_id=c["id"],ok=True,output="fake result "+c["id"],error=None,content=[],metadata=None)
                    elif method=="host.events.emit":events.extend(p["event"]);out={}
                    else:raise AssertionError(method)
                    send(id=m["id"],result=out)
                terminal=m["result"]
                if mode=="good":
                    assert terminal["status"]=="success" and terminal["result"]["output"]["text"]=="done",m
                    assert executed==["a","b","c"],executed
                    assert [v["role"] for v in terminal["result"]["new_messages"]]==["Assistant","Tool","Tool","Tool","Assistant"]
                    assert sampled==2 and len(checkpoints)==3 and events[-1]=="TurnFinished"
                else:
                    assert terminal["status"]=="error" and not executed and sampled==1 and "TurnFinished" not in events,m
                    if mode=="broken-json":
                        assert not allow and not checkpoints and "JSON" in terminal["failure"]["message"],m
                    elif mode=="cancel":
                        assert len(allow)==3 and len(checkpoints)==1 and "cance" in terminal["failure"]["message"].lower(),m
                    else:
                        assert len(allow)==len(calls) and len(checkpoints)==1 and "checkpoint refused" in terminal["failure"]["message"],m
                observed.append((mode,sampled,len(allow),len(checkpoints),len(executed),events))
            try:
                send(id="h:12:0",method="initialize",params=dict(component_id="repair-fixture",protocol_version="proteus.component/v1",exports=[manifest]))
                assert frame()["result"]["exports"][0]["module_id"]=="opencode_loop"
                for model in PROVIDERS:
                    for mode in ("good","cancel","refuse","missing","execute","broken-json"):invoke(model,mode)
                child.stdin.close()
                assert child.wait(timeout=12)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"forbidden-network").exists() and not list(work.iterdir())
        lists=[json.loads(line) for line in (root/"repair-lists.jsonl").read_text().splitlines()]
        assert [(tool,selected) for tool,_,selected in lists]==([("inspect_data","inspect_data")]*9+[("not_selected",None)])*2,lists
        sizes=[size for _,size,_ in lists]
        assert sizes==([96]*9+[2])*2 or sizes==([1]*9+[0])*2,sizes
        raw=b"".join(frames)
        print(prefix.name,len(frames),len(raw),hashlib.sha256(raw).hexdigest(),len(observed),len(lists),sum(sizes),flush=True)
        return raw,observed,sum(sizes)
if __name__=="__main__":
    assert len(sys.argv)>=3
    runs=[run(path) for path in sys.argv[1:]]
    for a,b in zip(runs[::2],runs[1::2],strict=True):
        assert a[:2]==b[:2] and [a[2],b[2]]==[1732,18]
