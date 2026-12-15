"""Run two installed Pi packages; temporary HOME, pinned SDK, synthetic host/transport only."""
from pathlib import Path
import hashlib
import json
import os
import re
import select
import subprocess as sp
import sys
import tempfile

PRELOAD = r"""
import {appendFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {Socket} from "node:net";
function deny() { appendFileSync("network","attempt"); throw new Error("Unexpected network"); }
globalThis.fetch = deny;
Socket.prototype.connect = deny;
const {ModelRuntime} = await import(pathToFileURL(process.env.SDK));
const counters = {set:0,clear:0};
if (process.env.COUNT === "yes") {
    const touched=new WeakSet(), set = Map.prototype.set, clear = Map.prototype.clear;
    Map.prototype.set = function (key,value) {
        if (typeof key === "string" && key.startsWith("fixture-call:")) { counters.set++; touched.add(this); }
        return set.call(this,key,value);
    };
    Map.prototype.clear = function () {
        if (touched.has(this)) counters.clear++;
        return clear.call(this);
    };
}
ModelRuntime.prototype.streamSimple = function (model,ctx,opts) {
    appendFileSync("contexts", JSON.stringify({model:model.id,ctx,session:opts.sessionId})+"\n");
    appendFileSync("counts", JSON.stringify(counters)+"\n");
    counters.set=0; counters.clear=0;
    const message={role:"assistant", provider:model.provider,api:model.api,model:model.id, timestamp:1,
        content:[{type:"text",text:"ack"}],stopReason:"stop",
        usage:{input:6,output:1,cacheRead:0,cacheWrite:0,totalTokens:7}};
    return {async *[Symbol.asyncIterator]() {
        yield {type:"start"}; yield {type:"text_delta",contentIndex:0,delta:"ack"};
        yield {type:"done",reason:"stop",message};
    }, async result() {return message;}};
};
"""

def row(role,*payloads, **more):
    return dict(role=role, parts=[dict(payload=x) for x in payloads], **more)

def call(name,i=0):
    return {"ToolCall":{"call":{"id":f"fixture-call:{i}","name":name,"args":{"x":i}}}}

def result(i=0):
    return {"ToolResult":{"result":{"call_id":f"fixture-call:{i}","output":"ok","ok":True,
        "content":[{"type":"json","value":{"a":i}}],"metadata":{"pi/details":{"i":i}}}}}

def tool(*parts): return row("Tool",*parts,name="fallback")

def cases():
    yield "empty",[],[]
    yield "unbound",[tool(result())],["fallback"]
    yield "previous",[row("Assistant",call("first")),tool(result())],["first"]
    yield "reset",[tool(result())],["fallback"]
    yield "later",[tool(result()),row("Assistant",call("later")),tool(result())],["fallback","later"]
    yield "after",[tool(call("one"),result(),call("two")),tool(result())],["two","two"]
    yield "missing",[tool(call("one"),result(),call(None)),tool(result())],["one","fallback"]
    yield "other",[tool(call("one",1),result(),call("two",1)),tool(result(1))],["fallback","two"]
    yield "emptyname",[tool(call("one"),result(),call("")),tool(result())],["",""]
    yield "old",[row("Assistant",call("real"),metadata={"pi_native":{"content":[{"type":"toolCall","name":"wrong"}]}}),
                 tool(result())],["real"]
    yield "opaque",[row("User",{"Opaque":{"format":"unknown"}},{"Image":{"image":{"path":"icon","mime_type":"image/png"}}}),
                    row("Assistant",{"Opaque":{"format":"pi/thinking","data":{"type":"thinking","redacted":True,"thinking":"hidden"}}},
                        call("vis")),tool(result())],["vis"]
    yield "many", [item for i in range(2048) for item in (row("Assistant",call("read",i)),tool(result(i)))],["read"] * 2048
    yield "malformed",[tool(result(),{"ToolCall":{"call":None}})],"reading 'id'"
    yield "precedence",[row("User",{"unsupported":{}},{"ToolCall":{"call":None}})],"reading 'id'"
    yield "missing_image",[row("User",{"Image":{"image":{"path":"absent-file"}}})],"ENOENT"
    yield "unsupported",[row("Assistant",{"unsupported":{}})],"Unsupported Pi message part"
    yield "again",[tool(result())],["fallback"]

def run(prefix,provider,model,count):
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        (root/'preload.mjs').write_text(PRELOAD)
        (root/'icon').write_bytes(b'img')
        env={"PATH":os.environ["PATH"],"HOME":temp,"LANG":"C.UTF-8","TZ":"UTC","PI_OFFLINE":"1",
             "XDG_CONFIG_HOME":temp+"/config","XDG_DATA_HOME":temp+"/data","XDG_CACHE_HOME":temp+"/cache",
             "PI_CODING_AGENT_DIR":temp+"/pi", "COUNT":"yes" if count else "no",
             "NODE_OPTIONS":"--import="+(root/"preload.mjs").as_uri(),
             "SDK":str(prefix/"share/pi-runtime/tool/pi-tools/node_modules/@earendil-works/pi-coding-agent/dist/core/model-runtime.js")}
        frames=[]; statuses=[]; callbacks=0; expected=[]
        with (root/"err").open("wb") as err, sp.Popen([prefix/"bin/proteus-pi-module"], cwd=root,
                env=env,stdin=sp.PIPE,stdout=sp.PIPE,stderr=err) as proc:
            def write(**kw):
                proc.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw)).encode()+b"\n")
                proc.stdin.flush()
            def send(i,method,params,stream=False):
                nonlocal callbacks
                rid=f"h:1:{i}"
                if i:
                    params={"export":{"slot":"model","module_id":"pi_codex"},"lineage":{
                        "root_invocation_id":rid,"parent_invocation_id":None,"depth":0},"params":params}
                write(id=rid,method=method,params=params)
                uuid=None
                while True:
                    assert select.select([proc.stdout],[],[],30)[0],(i,method)
                    raw=proc.stdout.readline()
                    assert raw, (root/"err").read_text()[-600:]
                    out=json.loads(raw)
                    frames.append(re.sub(rb'\b[\da-f]{8}-[\da-f]{4}-4[\da-f]{3}-[89ab][\da-f]{3}-[\da-f]{12}\b',b"<uuid>",raw))
                    if "method" in out:
                        assert out["method"]=="host.model.emit" and stream
                        assert out["params"]["invocation_id"]==rid
                        event=out["params"]["params"]
                        assert event["sequence"]==0 and event["event"]["TextDelta"]["text"]=="ack"
                        uuid=event["event"]["TextDelta"]["message_id"]; callbacks+=1
                        write(id=out["id"],result=None)
                        continue
                    assert rid==out["id"] and "result" in out,out
                    if uuid:
                        assert out["result"]["terminal"]["response"]["messages"][0]["id"]==uuid
                    return out["result"]
            try:
                binding=dict(slot="model",module_id="pi_codex",contract_version="v1",composition="select_one",
                             module_config={"implementation":provider},host_features=["model.quota.v1"])
                init=send(0,"initialize",dict(protocol_version="proteus.component/v1",component_id="fixture",exports=[binding]))
                assert init["exports"][0]["module_id"]=="pi_codex"
                ref={"provider":"pi_codex","model":model}
                assert send(1,"describe",{"model":ref})["adapter_id"]=="pi_codex"
                i=1
                for stream in (False,True):
                    for label,history,names in cases():
                        i+=1
                        req=dict(model=ref,messages=history,tools=[],instructions=[dict(text="prompt")],
                            reasoning={"effort":"high"},tool_choice="None",sampling={"temperature":None,"top_p":None},
                            limits={"max_output_tokens":None},cache={"routing_key":label,"cache_context":True})
                        reply=send(i,"stream",dict(request=req,stream=stream),stream)
                        terminal=reply["terminal"]
                        if isinstance(names,str):
                            assert terminal["kind"]=="stream_error" and names in terminal["failure"]["message"],reply
                            assert not reply["event_count"]; statuses.append("reject")
                        else:
                            assert terminal["kind"]=="response" and reply["event_count"]==int(stream),reply
                            expected.append((label,names)); statuses.append("ok")
                proc.stdin.close(); assert proc.wait(timeout=10)==0
            finally:
                if proc.poll() is None: proc.kill()
        assert not (root/"network").exists()
        contexts=(root/"contexts").read_bytes()
        seq=[json.loads(row) for row in contexts.splitlines()]
        counts=[json.loads(row) for row in (root/"counts").read_bytes().splitlines()]
        assert len(seq)==len(expected)==len(counts)
        large=[]
        for (label,names),sample,ops in zip(expected,seq,counts):
            assert sample["model"]==model and sample["session"]==label
            rows=sample["ctx"]["messages"]
            assert [r["toolName"] for r in rows if r["role"]=="toolResult"]==names,label
            if label=="opaque": assert rows[1]["content"][0]["data"]=="aW1n"
            if label=="many":large.append(ops)
        assert large[0]==large[1]
        print(provider,prefix.name,count,len(frames),callbacks,statuses.count("ok"),statuses.count("reject"),large[0],flush=True)
        return b"".join(frames),contexts,large[0]

def main():
    before,after=map(lambda s:Path(s).resolve(),sys.argv[1:])
    for provider,model in [("opencode-go","deepseek-v4.1-flash"),("openai-codex","gpt-5.6-luna")]:
        a,b,c,d=(run(pref,provider,model,count) for count in (False,True) for pref in (before,after))
        assert a[:2]==b[:2]==c[:2]==d[:2]
        assert c[2]=={"set":4096,"clear":2048} and d[2]=={"set":2048,"clear":0}
        for tag,x in zip(("frames","context"),a):
            print(provider,tag,len(x),hashlib.sha256(x).hexdigest(),flush=True)

if __name__=="__main__": main()
