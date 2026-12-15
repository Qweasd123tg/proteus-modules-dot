"""Compare two installed Pi prefixes: actual broker -> workflow -> nested model; SDK network replaced."""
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
import { appendFileSync } from "node:fs";
import { Socket } from "node:net";
import { pathToFileURL } from "node:url";
globalThis.fetch = Socket.prototype.connect = () => { appendFileSync("unexpected","!"); throw Error("unexpected network") };
const { ModelRuntime } = await import(pathToFileURL(process.env.SDK));
const counts = new Map();
ModelRuntime.prototype.streamSimple = function(model, ctx, opts) {
    const key = opts.sessionId;
    const index = counts.get(key) ?? 0;
    counts.set(key, index + 1);
    if (!key || index > 1) throw Error("wrong routing/key or extra request");
    const [scenario, end] = key.split("/");
    const stopReason = index ? "stop" : (scenario === "broken" ? "toolUse" : scenario);
    const text = index ? "done" : "first";
    if (scenario === "stop" && (end === "true" || end === "false")) {
        const row = ctx.messages.find(m => m.role === "assistant");
        if (row?.content[0]?.text !== "canonical" || row.content[0].textSignature !== "saved" ||
            row.model !== "previous-model" || row.responseId !== "saved-response" || row.stopReason !== "length")
            throw Error("wrong native header or stale content");
    }
    if (index && !ctx.messages.some(m => m.role === "toolResult" && m.toolCallId === "r1"))
        throw Error("missing recorded tool result");
    const content = [
        { type:"text", text, textSignature:"signature" },
        { type:"thinking", thinking:"hidden", redacted:true, thinkingSignature:"secret-fixture" },
    ];
    if (stopReason === "toolUse") content.push({ type:"toolCall", id:"r1", name:"read", arguments:{path:"note"} });
    const message = {
        role:"assistant", provider:model.provider, api:model.api, model:model.id, timestamp:0,
        responseId:"fixture/" + index, stopReason, usage:{input:17,output:7,totalTokens:27,cacheRead:2,cacheWrite:1},
        content, ...(end === "unset" ? {} : {endTurn:end==="true"}),
    };
    return { async *[Symbol.asyncIterator]() {
        yield {type:"start"};
        yield {type:"text_delta", contentIndex:0, delta:text};
        yield {type:"done",message};
    }, async result(){return message} };
};
"""
UUID=re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b')
REASONS={"stop":"Stop","length":"Length","toolUse":"ToolCalls","broken":"ToolCalls"}
CASES=[(reason,end) for reason in REASONS for end in ["true","false","unset"]]
CASES.extend((reason,"unset") for reason in ["error","aborted","future","decline","user","timeout","shutdown"])
CASES.append(("stop","recovered"))

def trial(prefix,provider,model):
    prefix=Path(prefix).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
        preload=home/"preload.mjs"; preload.write_text(PRELOAD)
        env=dict(PATH=os.environ["PATH"],HOME=tmp,PI_CODING_AGENT_DIR=tmp+"/pi",PI_OFFLINE="1",LANG="C.UTF-8",TZ="UTC",
                 XDG_CONFIG_HOME=tmp+"/config",XDG_CACHE_HOME=tmp+"/cache",XDG_DATA_HOME=tmp+"/data",
                 NODE_OPTIONS="--import="+preload.as_uri(),
                 SDK=str(prefix/"share/pi-runtime/tool/pi-tools/node_modules/@earendil-works/pi-coding-agent/dist/core/model-runtime.js"))
        frames=[]; ids={}; counts=dict(success=0,failed=0,samples=0,tools=0,checkpoints=0,declines=0,canceled=0)
        with (home/"stderr").open("wb") as err, subprocess.Popen([prefix/"bin/proteus-pi-module"],env=env,
                    cwd=tmp,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,text=True) as worker:
            def write(**kw):
                worker.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw))+"\n")
                worker.stdin.flush()
            def normalize(m):
                return ids.setdefault(m[0],"<id-"+str(len(ids))+">")
            def read():
                assert select.select([worker.stdout],[],[],25)[0],"timed out"
                line=worker.stdout.readline()
                assert line,(home/"stderr").read_text()[-300:]
                frames.append(UUID.sub(normalize,line.replace(str(prefix),"<prefix>")))
                return json.loads(line)
            def invoke(n,method,params,parent=None):
                rid="h:1:"+str(n)
                if n:
                    params={"export":dict(slot="model",module_id="pi_codex") if parent else dict(slot="workflow",module_id="pi_loop"),
                            "params":params,"lineage":dict(root_invocation_id=parent or rid,parent_invocation_id=parent,depth=int(bool(parent)))}
                write(id=rid,method=method,params=params)
                return rid
            try:
                common=dict(contract_version="v1",composition="select_one",host_features=[])
                binding=dict(**common,slot="model",module_id="pi_codex",module_config=dict(implementation=provider))
                loop=dict(**common,slot="workflow",module_id="pi_loop",module_config=dict(catalog_provider=provider))
                invoke(0,"initialize",dict(protocol_version="proteus.component/v1",component_id="fixture",exports=[loop,binding]))
                assert [e["module_id"] for e in read()["result"]["exports"]]==["pi_loop","pi_codex"]
                ref=dict(provider="pi_codex",model=model)
                tool=dict(name="read",description="synthetic",surface={"kind":"function","strict":False},
                          input_schema=dict(type="object",properties=dict(path=dict(type="string")),required=["path"]))
                helper=dict(id="r1",name="read",args=dict(path="note"),surface="function",raw_arguments=None)
                user=dict(id="m0",role="User",phase=None,name=None,metadata=None,tool_call_id=None,
                          parts=[dict(part_id="p0",scope="conversation",provenance="user",payload={"Text":{"text":"read the file"}})])
                for n,(case,end) in enumerate(CASES,1):
                    key=case+"/"+end
                    runtime=dict(instructions=[],model_ref=ref,reasoning=dict(effort="high",summary=True),
                                 conversation=dict(session_id=key))
                    history=[user]
                    if case=="stop" and end in ("true","false"):
                        header=dict(role="assistant",provider=provider,model="previous-model",api="old-api",timestamp=1,
                                    responseId="saved-response",stopReason="length",
                                    usage=dict(input=17,output=7,totalTokens=27,cacheRead=2,cacheWrite=1))
                        record=(dict(**header,content=[dict(type="text",text="obsolete",textSignature="saved")]) if end=="true"
                                else dict(header=header,parts=[dict(textSignature="saved")]))
                        history.insert(0,dict(id="saved",role="Assistant",name=None,tool_call_id=None,phase=None,
                            metadata=dict(pi_native=record),parts=[dict(part_id="p9",scope="conversation",provenance="model",
                                                                       payload={"Text":{"text":"canonical"}})]))
                    rid=invoke(n,"run",dict(task=dict(cwd="/work",text="read the file"),history=history,runtime=runtime))
                    steps=executed=0; observed=[]; authorized=[]
                    while True:
                        row=read()
                        if row["id"]==rid: break
                        assert row["params"]["invocation_id"]==rid
                        p=row["params"]["params"]; method=row["method"]
                        if method=="host.events.emit": answer={}
                        elif method=="host.context.build": answer={"chunks":[]}
                        elif method=="host.tools.select": answer={"output":{"tools":[tool]}}
                        elif method=="host.context.prepare":
                            answer=dict(output=dict(changed=False,messages=p["input"]["messages"]),target=None)
                        elif method=="host.model.stream.start":
                            steps+=1; counts["samples"]+=1
                            assert steps<=2 and p["request"]["model"]==ref
                            assert p["request"]["cache"]["routing_key"]==key
                            sub=invoke(100+counts["samples"],"stream",dict(request=p["request"],stream=True),rid)
                            out=read();assert out["method"]=="host.model.emit",out
                            chunk=out["params"]["params"]["event"]["TextDelta"]
                            assert chunk["text"]==("first" if steps==1 else "done")
                            if case=="decline":
                                write(id=out["id"],error=dict(code=-32000,message="fixture declined"));counts["declines"]+=1
                            else:
                                if case in ("user","timeout","shutdown"):
                                    write(method="$/cancelRequest",params=dict(invocation_id=sub,cause=case));counts["canceled"]+=1
                                write(id=out["id"],result=None)
                            out=read(); assert out["id"]==sub,out
                            term=out["result"]["terminal"]
                            if case in ("error","aborted","decline","user","timeout","shutdown"):
                                assert term["kind"]=="stream_error"
                                if case in ("user","timeout","shutdown","aborted"):
                                    assert term["failure"]["kind"]=="interrupted"
                                assert out["result"]["event_count"]==int(case in ("error","aborted"))
                                sampled=dict(type="error",failure=term["failure"])
                            else:
                                assert term["kind"]=="response"
                                reply=term["response"]; msg=reply["messages"][0]
                                assert msg["id"]==chunk["message_id"] and msg["id"] not in observed
                                observed.append(msg["id"])
                                assert reply.get("finish_reason")==("Stop" if steps>1 else REASONS.get(case))
                                assert reply["end_turn"]==({"true":True,"false":False,"recovered":False}.get(end))
                                header=msg["metadata"]["pi_native"]["header"]
                                assert "content" not in header and header["responseId"]=="fixture/"+str(steps-1)
                                assert header["model"]==model
                                assert msg["parts"][1]["payload"]["Opaque"]["data"]["redacted"]
                                assert reply["usage"]["input_tokens"]==20
                                sampled=dict(type="response",response=reply)
                            answer=dict(stream_id="stream")
                        elif method=="host.model.stream.next": answer=sampled
                        elif method=="host.history.checkpoint":
                            counts["checkpoints"]+=1; authorized=p["tool_results"]
                            answer={"revision":None}
                        elif method=="host.tools.execute":
                            assert p["call"]==authorized[0]["execution_call"]==helper
                            assert steps==1
                            executed+=1; counts["tools"]+=1
                            answer=dict(call_id="r1",ok=case!="broken",output="result",error="bad" if case=="broken" else None,
                                        content=[],metadata=None)
                        else: raise AssertionError(method)
                        write(id=row["id"],result=answer)
                    result=row["result"]
                    if case in REASONS:
                        assert result["status"]=="success",(case,end,result)
                        assert executed==int(case in ("toolUse","broken")) and steps==1+executed,(case,end,steps,executed)
                        assert result["result"]["output"]["text"]==("done" if executed else "first")
                        counts["success"]+=1
                    else:
                        assert result["status"]=="error" and executed==0 and steps==1,(case,result)
                        counts["failed"]+=1
                worker.stdin.close(); assert worker.wait(timeout=15)==0 and not worker.stdout.read()
            finally:
                if worker.poll() is None: worker.kill()
        assert not (home/"unexpected").exists()
        data="".join(frames).encode()
        print(provider,prefix.name,len(CASES),counts,len(ids),len(frames),len(data),hashlib.sha256(data).hexdigest(),flush=True)
        return data

if __name__=="__main__":
    assert len(sys.argv)>=3
    for provider,model in [("opencode-go","deepseek-v4.1-flash"),("openai-codex","gpt-5.6-luna")]:
        runs=[trial(path,provider,model) for path in sys.argv[1:]]
        assert all(row==runs[0] for row in runs)
