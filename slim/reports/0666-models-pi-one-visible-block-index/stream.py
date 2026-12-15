"""Compare installed Pi workers, synthetic stream only, with offline HOME and late ACKs."""
import hashlib
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import tempfile

PRELOAD=r"""
import {appendFileSync} from "node:fs";
import {Socket} from "node:net";
import {pathToFileURL} from "node:url";
globalThis.fetch=Socket.prototype.connect=()=>{appendFileSync("unexpected","!");throw Error("unexpected network")};
const {ModelRuntime}=await import(pathToFileURL(process.env.SDK));
ModelRuntime.prototype.streamSimple=function(model,ctx,opts){
  const label=opts.sessionId;
  const message={
    role:"assistant",provider:model.provider,api:model.api,model:model.id,timestamp:0,
    stopReason:label==="aborted"?"aborted":"stop",
    usage:{input:7,output:3,totalTokens:10,cacheRead:0,cacheWrite:0},
    content:[
      {type:"text",text:"A!"},
      {type:"text",text:" B"},
      {type:"thinking",thinking:"\tR "},
      {type:"thinking",thinking:"hidden",thinkingSignature:"private-tag",redacted:true},
      {type:"thinking",thinking:"\u0085S"},
      {type:"text",text:"\u3000"},
    ]
  };
  const text=(contentIndex,delta)=>({type:"text_delta",contentIndex,delta});
  const thought=(contentIndex,delta)=>({type:"thinking_delta",contentIndex,delta,partial:message});
  return {async *[Symbol.asyncIterator](){
    yield {type:"start"};
    yield text(1," ");
    yield thought(2,"\t");
    yield thought(3,"hidden");
    yield thought(0,"mismatch");
    yield text(5,"\u3000");
    yield {type:"text_end",contentIndex:5};
    yield text(0,"A"); yield thought(2,"R");
    yield text(0,"!");
    yield {type:"text_end",contentIndex:0};
    yield thought(4,"\u0085");
    yield thought(2," "); yield {type:"thinking_end",contentIndex:2};
    yield thought(4,"S"); yield {type:"thinking_end",contentIndex:4};
    yield text(1,"B"); yield {type:"text_end",contentIndex:1};
    if(label==="transport") throw Object.assign(Error("ECONNRESET"),{code:"ECONNRESET"});
    yield {type:"done",message};
  },async result(){return message}};
};
"""
EXPECTED=[("TextDelta","A"),("ReasoningDelta","\tR"),("TextDelta","!"),("ReasoningDelta"," "),("ReasoningDelta","\n\u0085S"),("TextDelta","\n B")]
CASES=[("normal",True,None),("off",False,None),("transport",True,None),("aborted",True,None)]
CASES.extend((cause,True,at) for cause in ["decline","user","timeout","shutdown"] for at in range(len(EXPECTED)))
CASES.append(("recovered",True,None))
ID=re.compile(rb'\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b')

def run(prefix,provider,model):
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
        preload=home/"preload.mjs"; preload.write_text(PRELOAD)
        env=dict(PATH=os.environ["PATH"],HOME=tmp,PI_CODING_AGENT_DIR=tmp+"/pi",PI_OFFLINE="1",LANG="C.UTF-8",TZ="UTC",
                 XDG_CONFIG_HOME=tmp+"/config",XDG_CACHE_HOME=tmp+"/cache",XDG_DATA_HOME=tmp+"/data",
                 NODE_OPTIONS="--import="+preload.as_uri(),
                 SDK=str(prefix/"share/pi-runtime/tool/pi-tools/node_modules/@earendil-works/pi-coding-agent/dist/core/model-runtime.js"))
        records=[];callbacks=0; acknowledged=0; used=set(); errors=[]
        with (home/"stderr").open("wb") as err, subprocess.Popen([prefix/"bin/proteus-pi-module"],env=env,
                    cwd=tmp,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err) as worker:
            def write(**kw):
                worker.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw)).encode()+b"\n")
                worker.stdin.flush()
            def read():
                assert select.select([worker.stdout],[],[],30)[0],"timed out"
                line=worker.stdout.readline()
                assert line,(home/"stderr").read_text()[-300:]
                records.append(ID.sub(b"<uuid>",line)); return json.loads(line)
            def invoke(n,method,params):
                rid="h:1:"+str(n)
                if n:
                    params={"export":{"slot":"model","module_id":"pi_codex"},"params":params,
                            "lineage":{"root_invocation_id":rid,"parent_invocation_id":None,"depth":0}}
                write(id=rid,method=method,params=params)
                return rid
            try:
                binding=dict(slot="model",module_id="pi_codex",contract_version="v1",composition="select_one",
                             host_features=["model.quota.v1"],module_config={"implementation":provider})
                invoke(0,"initialize",dict(protocol_version="proteus.component/v1",component_id="fixture",exports=[binding]))
                assert read()["result"]["exports"][0]["module_id"]=="pi_codex"
                ref=dict(provider="pi_codex",model=model)
                invoke(1,"describe",dict(model=ref))
                assert read()["result"]["adapter_id"]=="pi_codex"
                for i,(label,stream,fail) in enumerate(CASES,start=2):
                    request=dict(model=ref,messages=[],tools=[],instructions=[],tool_choice="None",reasoning=dict(effort="high"),
                                 sampling=dict(temperature=None,top_p=None),limits=dict(max_output_tokens=None),
                                 cache=dict(routing_key=label,cache_context=True))
                    rid=invoke(i,"stream",dict(request=request,stream=stream))
                    count=acked=0; uid=None
                    while True:
                        data=read()
                        if "method" not in data: break
                        assert data["method"]=="host.model.emit" and stream
                        assert data["params"]["invocation_id"]==rid
                        event=data["params"]["params"]
                        assert event["sequence"]==count
                        kind,value=EXPECTED[count]; assert list(event["event"])==[kind]
                        payload=event["event"][kind]
                        assert payload["text"]==value,(payload,value)
                        if not uid:
                            uid=payload["message_id"]; assert uid not in used; used.add(uid)
                        assert payload["message_id"]==uid
                        if count==fail:
                            if label=="decline":
                                write(id=data["id"],error={"code":-32000,"message":"rejected by fixture"})
                            else:
                                write(method="$/cancelRequest",params={"invocation_id":rid,"cause":label})
                                write(id=data["id"],result=None) # Late ACK must be ignored, not count.
                        else:
                            write(id=data["id"],result=None); acked+=1
                        count+=1
                    callbacks+=count; acknowledged+=acked
                    assert data["id"]==rid and "result" in data,data
                    assert count==(fail+1 if fail is not None else len(EXPECTED) if stream else 0)
                    out=data["result"]; terminal=out["terminal"]
                    assert out["event_count"]==acked,(label,out)
                    if fail is None and label not in ("transport","aborted"):
                        assert terminal["kind"]=="response"
                        row=terminal["response"]["messages"][0]
                        if stream: assert row["id"]==uid
                        assert row["parts"][3]["payload"]["Opaque"]["data"]["thinkingSignature"]=="private-tag"
                    else:
                        assert terminal["kind"]=="stream_error",terminal
                        error=terminal["failure"]; errors.append(error["kind"])
                        if label in ("user","timeout","shutdown","aborted"): assert error["kind"]=="interrupted",error
                        if label=="decline": assert error["message"]=="rejected by fixture"
                worker.stdin.close(); assert worker.wait(timeout=15)==0
            finally:
                if worker.poll() is None: worker.kill()
        assert not (home/"unexpected").exists()
        body=b"".join(records)
        print(provider,prefix.name,len(CASES),len(records),callbacks,acknowledged,len(errors),len(body),hashlib.sha256(body).hexdigest(),flush=True)
        return body
for provider,model in [("opencode-go","deepseek-v4.1-flash"),("openai-codex","gpt-5.6-luna")]:
    left,right=(run(path,provider,model) for path in sys.argv[1:])
    assert left==right
