"""Tests the installed SDK's argument coercion, checkpoint binding and cancellation."""
from pathlib import Path
import hashlib, json, os, re, select, subprocess, sys, tempfile

PRELOAD=r"""
import { Socket } from 'node:net';
import { appendFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
globalThis.fetch = Socket.prototype.connect = () => {
    appendFileSync('external','!'); throw Error('Unexpected network');
};
const actualClone = globalThis.structuredClone;
let binding = false, count = 0;
globalThis.structuredClone = (...args) => {
    if (binding) count++;
    return actualClone(...args);
};
globalThis.__arch176Witness = (impl, call, tool) => {
    if (binding) throw new Error('reentrant binder witness');
    binding = true; count = 0;
    try { return impl(call,tool); }
    finally {
        binding = false;
        appendFileSync('clone-calls', JSON.stringify({id:call.id, prepare:!!tool?.prepareArguments, count})+'\n');
    }
};
registerHooks({load(url,context,next) {
    const result=next(url,context);
    if (!url.endsWith('/workflow/pi-runtime/tool-arguments.mjs')) return result;
    const mark='export function executionCall(call, tool) {';
    const source=Buffer.from(result.source).toString();
    if(source.split(mark).length!==2) throw Error('Pi bind site changed');
    return {...result,source:source.replace(mark,'function actualExecutionCall(call, tool) {') +
        '\nexport function executionCall(call, tool) { return globalThis.__arch176Witness(actualExecutionCall,call,tool); }\n'};
}});
"""
UUID = re.compile(rb"\b[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b")
cases = (
    ("read", "read", {"path":"fixture.txt","offset":"3","limit":"2"}, {"path":"fixture.txt","offset":3,"limit":2}, None),
    ("write", "write", {"path":"fixture.txt","content":"Привет 🚀"}, {"path":"fixture.txt","content":"Привет 🚀"}, None),
    ("edit", "edit", {"path":"fixture.txt","oldText":"alpha","newText":"beta"}, {"path":"fixture.txt","edits":[{"oldText":"alpha","newText":"beta"}]}, None),
    ("edit-json", "edit", {"path":"fixture.txt","edits":'[{"oldText":"a","newText":"b"}]'}, {"path":"fixture.txt","edits":[{"oldText":"a","newText":"b"}]}, None),
    ("read-invalid", "read", {"offset":7}, None, None),
    ("unknown-tool", "fixture-unknown", {"path":"fixture.txt"}, None, None),
    ("cancel-model", "read", {"path":"fixture.txt","offset":"5"}, {"path":"fixture.txt","offset":5}, "model"),
    ("cancel-ack", "read", {"path":"fixture.txt","offset":"5"}, {"path":"fixture.txt","offset":5}, "checkpoint"),
    ("refuse-ack", "edit", {"path":"fixture.txt","oldText":"a","newText":"b"}, {"path":"fixture.txt","edits":[{"oldText":"a","newText":"b"}]}, "refusal"),
)
def msg(ident, role, payload):
    return dict(id=ident, role=role, phase=None, name=None, tool_call_id=None, metadata=None,
                parts=[dict(part_id=ident+"-part",scope="conversation",provenance="source",payload=payload)])

def run(prefix, provider, optimized=None):
    prefix=Path(prefix).resolve()
    if optimized is None:optimized=prefix.name.endswith("edit")
    with tempfile.TemporaryDirectory() as temp:
        scratch=Path(temp)
        fixture=scratch/"fixture.txt"
        fixture.write_bytes(b"alpha\nbeta\n")
        guard=scratch/"guard.mjs"
        guard.write_text(PRELOAD)
        env=dict(HOME=temp,PATH=os.environ["PATH"],LANG="C.UTF-8",TZ="UTC",
                 PI_OFFLINE="1",PI_CODING_AGENT_DIR=temp+"/pi",NODE_OPTIONS="--import="+guard.as_uri(),
                 XDG_CONFIG_HOME=temp+"/cfg",XDG_DATA_HOME=temp+"/data",XDG_CACHE_HOME=temp+"/cache",XDG_STATE_HOME=temp+"/state")
        workflow=dict(slot="workflow",module_id="pi_loop")
        tool=dict(slot="tool",module_id="pi_tools")
        def contract(p,compo,config):
            return dict(**p,contract_version="v1",composition=compo,module_config=config,host_features=[])
        exports=[contract(workflow,"select_one",{"catalog_provider":provider}),contract(tool,"ordered_many",{})]
        ref=dict(provider="profile-fixture",model="gpt-5.6-luna" if provider=="openai-codex" else "deepseek-v4.1-flash")
        ids={};frames=[];turns=0;executed=0;rejected=0;cancels=0
        with (scratch/"err").open("wb") as err, subprocess.Popen([prefix/"bin/proteus-pi-module"],env=env,cwd=scratch,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as proc:
            def send(**item):
                proc.stdin.write(json.dumps(dict(jsonrpc="2.0",**item)).encode()+b"\n")
                proc.stdin.flush()
            def receive():
                assert select.select([proc.stdout],[],[],20)[0], (scratch/"err").read_text()[-500:]
                line=proc.stdout.readline()
                assert line,(scratch/"err").read_text()[-500:]
                frames.append(UUID.sub(lambda m:ids.setdefault(m[0],f"<uuid{len(ids)}>".encode()),line.replace(temp.encode(),b"<fixture>")))
                return json.loads(line)
            def invoke(rid,target,method,body):
                send(id=rid,method=method,params=dict(export=target,params=body,
                     lineage=dict(root_invocation_id=rid,parent_invocation_id=None,depth=0)))
            try:
                send(id="h:1:0",method="initialize",params=dict(protocol_version="proteus.component/v1",
                         component_id="prepared-binding-fixture",exports=exports))
                init=receive()
                assert [e["module_id"] for e in init["result"]["exports"]]==["pi_loop","pi_tools"],init
                invoke("h:1:1",tool,"list",None)
                specs={t["spec"]["name"]:t["spec"] for t in receive()["result"]["result"]}
                assert {"read","write","edit"} <= specs.keys()
                for num,(case,name,args,expected,stop) in enumerate(cases,2):
                    rid=f"h:1:{num}"
                    original=dict(id="call-"+case,name=name,args=args,raw_arguments=json.dumps(args,ensure_ascii=False),surface="function")
                    desired=dict(original,args=expected if expected is not None else args)
                    starter=msg("user-"+case,"User",{"Text":{"text":"Synthetic hand-off"}})
                    used=specs.get(name,specs["read"])
                    runtime=dict(model_ref=ref,reasoning=dict(effort="high"),instructions=[
                        dict(kind="System",priority=44,text="Follow the synthetic fixture instructions.")])
                    invoke(rid,workflow,"run",dict(task={"cwd":temp,"text":"Fixture only"},runtime=runtime,history=[starter]))
                    samples=0;calls=0;reserved=0;refused=False;aborted=False;done=False
                    while True:
                        m=receive()
                        if m["id"]==rid:break
                        assert m["params"]["invocation_id"]==rid
                        callback,p=m["method"],m["params"]["params"]
                        if callback=="host.events.emit":
                            done|="TurnFinished" in p["event"]
                            ret={}
                        elif callback=="host.context.build":ret=dict(chunks=[],token_estimate=None)
                        elif callback=="host.tools.select":ret=dict(output={"tools":[used]},candidates=[])
                        elif callback=="host.context.prepare":
                            ret=dict(output=dict(messages=p["input"]["messages"],changed=False),target=None)
                        elif callback=="host.model.stream.start":
                            samples+=1
                            assert p["request"]["model"]==ref and p["request"]["reasoning"]["effort"]=="high"
                            if samples==2:
                                t=p["request"]["messages"][-1]["parts"][0]["payload"]["ToolResult"]["result"]
                                assert t["ok"]==(expected is not None),(case,t)
                            ret={"stream_id":"stream-"+str(samples)}
                        elif callback=="host.model.stream.next":
                            if stop=="model":
                                assert samples==1
                                send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                                aborted=True
                            if samples==1:
                                r=dict(messages=[msg("first-"+case,"Assistant",{"ToolCall":{"call":original}})],
                                       tool_calls=[original],finish_reason="ToolCalls",usage={"input_tokens":1,"output_tokens":2})
                            else:
                                r=dict(messages=[msg("done-"+case,"Assistant",{"Text":{"text":"Done"}})],
                                       tool_calls=[],finish_reason="Stop",usage={"input_tokens":3,"output_tokens":4})
                            ret={"type":"response","response":r}
                        elif callback=="host.history.checkpoint":
                            rs=p["tool_results"]
                            if rs:
                                reserved+=1
                                assert reserved==1 and len(rs)==1 and calls==0
                                assert rs[0]["call_id"]==original["id"] and rs[0]["execution_call"]==desired,(case,rs)
                                raw=p["history"]["new_messages"][-1]["parts"][0]["payload"]["ToolCall"]["call"]
                                assert raw==original,(case,raw)
                                if stop=="checkpoint":
                                    send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                                    aborted=True
                                if stop=="refusal":
                                    send(id=m["id"],error={"code":-32000,"message":"Approved binding rejected by fixture"})
                                    refused=True
                                    continue
                            ret=dict(revision=42, history=p["history"], messages=[starter,*p["history"]["new_messages"]])
                        elif callback=="host.tools.execute":
                            assert not refused and not aborted and expected is not None and reserved==1 and calls==0
                            assert p["call"]==desired,(case,p)
                            calls+=1
                            ret=dict(call_id=original["id"],ok=True,output="Synthetic tool result",error=None,content=[],metadata=None)
                        else:raise AssertionError(callback)
                        send(id=m["id"],result=ret)
                    if stop:
                        result=m.get("result",{})
                        assert result.get("status")=="error" or "error" in m,(case,m)
                        assert calls==0 and not done and samples==1,(case,m)
                        assert reserved==(stop!="model")
                        if aborted:cancels+=1
                        if refused:rejected+=1
                    else:
                        result=m.get("result",{})
                        assert result.get("status")=="success" and result["result"]["output"]["text"]=="Done",(case,m)
                        assert samples==2 and calls==(expected is not None) and reserved==1 and done
                        executed+=calls
                    turns+=1
                assert (turns,executed,rejected,cancels)==(9,4,1,2)
                proc.stdin.close()
                assert proc.wait(timeout=15)==0 and not proc.stdout.read()
            finally:
                if proc.poll() is None:proc.kill()
        assert not (scratch/"external").exists() and fixture.read_bytes()==b"alpha\nbeta\n"
        calls=[json.loads(x) for x in (scratch/"clone-calls").read_text().splitlines()]
        received={v["id"]:v for v in calls}
        expected_counts={"read":1,"write":1,"edit":2,"edit-json":2,"read-invalid":1,"unknown-tool":0,"cancel-ack":1,"refuse-ack":2}
        if not optimized:
            for name in ["read","write","read-invalid","cancel-ack"]:expected_counts[name]+=1
        assert len(calls)==len(expected_counts) and {k:v["count"] for k,v in received.items()}=={"call-"+k:v for k,v in expected_counts.items()},(calls,optimized)
        data=b"".join(frames)
        print(prefix.name,provider,"frames",len(frames),len(data),hashlib.sha256(data).hexdigest(),
              "bindings",len(received),"clone_calls",sum(v["count"] for v in received.values()),
              "tool_calls",executed,"cancels",cancels,"refusals",rejected,flush=True)
        return data

if __name__=="__main__":
    for provider in ("openai-codex","opencode-go"):
        traces=[run(path,provider) for path in sys.argv[1:]]
        assert len(traces)==2 and traces[0]==traces[1]
