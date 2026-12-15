"""Installed Pi SDK workflow: prove one end-of-turn projection of accepted assistant output."""
from pathlib import Path
import copy, hashlib, json, os, re, select, subprocess, sys, tempfile

PRELOAD=r"""
import { Socket } from 'node:net';
import { appendFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
globalThis.fetch=Socket.prototype.connect=()=>{
    appendFileSync('external','!');throw Error('Unexpected network');
};
globalThis.__arch177Join = pieces => {
    const text=pieces.join('\n');
    appendFileSync('output-projections',JSON.stringify(text)+'\n');
    return text;
};
globalThis.__arch177Accepted = rows => {
    const data=rows.map(row=>({role:row.role,text:(Array.isArray(row.content)?row.content:[])
        .filter(block=>block.type==='text').map(block=>block.text)}));
    appendFileSync('native-results',JSON.stringify(data)+'\n');
};
registerHooks({load(url,context,next){
    const item=next(url,context);
    if (url.endsWith('/workflow/pi-runtime/loop.mjs')) {
        const source=Buffer.from(item.source).toString();
        const mark='fragments.join("\\n")';
        if(source.split(mark).length!==2) throw Error('Pi final projection site missing');
        return {...item,source:source.replace(mark,'globalThis.__arch177Join(fragments)')};
    }
    if (url.includes('/@earendil-works/pi-agent-core/')&&url.endsWith('/dist/agent-loop.js')) {
        const source=Buffer.from(item.source).toString();
        const mark='await runLoop(currentContext, newMessages, config, signal, emit, streamFn ?? getDefaultStreamFn());';
        if(source.split(mark).length!==3) throw Error('Pi accepted history site missing');
        return {...item,source:source.replace(mark,mark+'\n    globalThis.__arch177Accepted(newMessages);')};
    }
    return item;
}});
"""
UUID=re.compile(rb"\b[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b")
CASES=(
    ("single",("single",),"first π\n\nline\nlast 🚀",None),
    ("blank",("blank",),"",None),
    ("multi",("tool","tool","tool","tool","tool","done"),"final 6\n\nlast",None),
    ("cancel-late",("tool","done"),None,"cancel"),
    ("refuse-late",("tool","done"),None,"refuse"),
    ("native-error",("tool","bad"),None,"native-error"),
    ("token-limit",("truncated","done"),"final 2\n\nlast",None),
    ("rewrite-ack",("done",),"final 1\n\nlast","rewrite"),
    ("empty-after-tool",("tool","blank"),"",None),
)
READ=dict(name="read",description="Synthetic bound read",input_schema=dict(type="object",
    properties=dict(path=dict(type="string")),required=["path"]))
def msg(ident,role,contents):
    return dict(id=ident,role=role,phase=None,name=None,tool_call_id=None,metadata=None,
        parts=[dict(part_id=f"{ident}.{i}",provenance="model" if role=="Assistant" else "user",scope="conversation",payload=p)
               for i,p in enumerate(contents)])
def text(t):return dict(Text=dict(text=t))
def hidden(t):return dict(Reasoning=dict(text=t,signature=None))
def mock_reply(case,step,mode):
    used=mode in {"tool","truncated"}
    call=dict(id=f"read-{case}-{step}",name="read",args=dict(path="synthetic-only"),raw_arguments=None,surface="function")
    if used:
        messages=[msg(f"{case}-{step}","Assistant",[text(f"intermediate {step}"),hidden("thought"),dict(ToolCall=dict(call=call))])]
        visible=f"intermediate {step}"
    elif mode=="blank":
        messages=[msg(f"{case}-{step}","Assistant",[hidden("pure reasoning")])]
        visible=""
    elif mode=="single":
        messages=[msg(f"{case}-first","Assistant",[text("first π"),hidden("not visible"),text(""),text("line")]),
                  msg(f"{case}-last","Assistant",[text("last 🚀")])]
        visible="first π\n\nline\nlast 🚀"
    else:
        messages=[msg(f"{case}-{step}","Assistant",[text(f"final {step}"),hidden("not visible"),text(""),text("last")])]
        visible=f"final {step}\n\nlast"
    finish={"tool":"ToolCalls","truncated":"Length","bad":"Error"}.get(mode,"Stop")
    return dict(messages=messages,finish_reason=finish,tool_calls=[call] if used else [],
                usage=dict(input_tokens=71+step,output_tokens=4,reasoning_output_tokens=0)),visible

def run(prefix, provider, optimized=None):
    prefix=Path(prefix).resolve()
    if optimized is None:optimized=prefix.name.endswith("edit")
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        preload=root/"guard.mjs";preload.write_text(PRELOAD)
        env=dict(HOME=tmp,PATH=os.environ["PATH"],LANG="C.UTF-8",TZ="UTC",
                 NODE_OPTIONS="--import="+preload.as_uri(),PI_OFFLINE="1",PI_CODING_AGENT_DIR=tmp+"/pi",
                 XDG_CONFIG_HOME=tmp+"/cfg",XDG_DATA_HOME=tmp+"/data",XDG_CACHE_HOME=tmp+"/cache",XDG_STATE_HOME=tmp+"/state")
        match=dict(slot="workflow",module_id="pi_loop")
        binding=dict(**match,composition="select_one",contract_version="v1",module_config=dict(catalog_provider=provider),host_features=[])
        ref=dict(provider="example-selected-route",model="gpt-5.6-luna" if provider=="openai-codex" else "deepseek-v4.1-flash")
        objects={};frames=[];steps=0;effects=0;accepted=0;projections=0
        native=[]
        def lines(name):
            p=root/name
            return [json.loads(line) for line in p.read_text().splitlines()] if p.is_file() else []
        with (root/"stderr").open("wb") as err, subprocess.Popen([prefix/"bin/proteus-pi-module"],env=env,cwd=root,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0) as child:
            def send(**x):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**x)).encode()+b"\n")
                child.stdin.flush()
            def read():
                assert select.select([child.stdout],[],[],30)[0],(root/"stderr").read_text()[-400:]
                raw=child.stdout.readline()
                assert raw,(root/"stderr").read_text()[-450:]
                frames.append(UUID.sub(lambda m:objects.setdefault(m[0],f"<uuid{len(objects)}>".encode()),raw.replace(tmp.encode(),b"<tmp>")))
                return json.loads(raw)
            try:
                send(id="h:7:0",method="initialize",params=dict(protocol_version="proteus.component/v1",component_id="final-summary-fixture",exports=[binding]))
                assert read()["result"]["exports"][0]["module_id"]=="pi_loop"
                for index,(case,plan,expected,special) in enumerate(CASES,1):
                    rid=f"h:7:{index}"
                    initial=[msg("user-initial","User",[text("Local fixture question")])]
                    send(id=rid,method="run",params=dict(export=match,params=dict(history=initial,
                         task=dict(cwd=tmp,text="Synthetic turn only"),runtime=dict(model_ref=ref,reasoning=dict(effort="high"),instructions=[])),
                         lineage=dict(root_invocation_id=rid,parent_invocation_id=None,depth=0)))
                    sample=0;tool_calls=0;refusal=False;wrote=False;built=[];published=[];binding_id=None
                    while True:
                        m=read()
                        if m["id"]==rid:break
                        method,p=m["method"],m["params"]["params"]
                        assert m["params"]["invocation_id"]==rid
                        if method=="host.context.build":ret=dict(chunks=[],token_estimate=None)
                        elif method=="host.tools.select":ret=dict(output=dict(tools=[READ]),candidates=[])
                        elif method=="host.context.prepare":ret=dict(output=dict(messages=p["input"]["messages"],changed=False),target=None)
                        elif method=="host.model.stream.start":
                            sample+=1;steps+=1
                            assert sample<=len(plan),(case,sample)
                            assert p["request"]["model"]==ref
                            if sample>1:
                                toolResult=p["request"]["messages"][-1]["parts"][0]["payload"]["ToolResult"]["result"]
                                assert toolResult["ok"]==(plan[sample-2]=="tool"),(case,toolResult)
                            ret={"stream_id":f"stream-{case}-{sample}"}
                        elif method=="host.model.stream.next":
                            mode=plan[sample-1]
                            response,visible=mock_reply(case,sample,mode)
                            if special=="cancel" and sample==2:
                                send(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                            elif mode!="bad":
                                built.append(visible)
                            ret=dict(type="response",response=response)
                        elif method=="host.history.checkpoint":
                            reserve=p["tool_results"]
                            if reserve:
                                assert len(reserve)==1 and plan[sample-1] in {"tool","truncated"}
                                assert reserve[0]["execution_call"]["id"]==f"read-{case}-{sample}"
                                binding_id=reserve[0]["execution_call"]["id"]
                            if special=="refuse" and sample==2:
                                send(id=m["id"],error=dict(code=-32000,message="Fixture refused the second checkpoint"))
                                refusal=True
                                continue
                            progress=p["history"]
                            if special=="rewrite" and not wrote:
                                progress=copy.deepcopy(progress)
                                progress["new_messages"][-1]["parts"][0]["payload"]["Text"]["text"]="different checkpoint text"
                                wrote=True
                            ret=dict(revision=13,history=progress,messages=[*initial,*progress["new_messages"]])
                        elif method=="host.tools.execute":
                            assert plan[sample-1]=="tool" and not refusal and p["call"]["id"]==binding_id,(case,p)
                            tool_calls+=1;effects+=1;binding_id=None
                            ret=dict(call_id=p["call"]["id"],ok=True,output="No actual tool effects",error=None,content=[],metadata=None)
                        elif method=="host.events.emit":
                            if "TurnFinished" in p["event"]:published.append(p["event"]["TurnFinished"]["output"]["text"])
                            ret={}
                        else:raise AssertionError((case,method,m))
                        send(id=m["id"],result=ret)
                    assert sample==len(plan) and tool_calls==plan.count("tool"),(case,m)
                    result=m.get("result",{})
                    new_native=lines("native-results")[accepted:]
                    new_projections=lines("output-projections")[projections:]
                    if expected is None:
                        assert result.get("status")=="error" or "error" in m,(case,m)
                        assert not published and not new_native,(case,m,new_native)
                        expected_proj=[] if optimized else built
                    else:
                        assert result["status"]=="success" and result["result"]["output"]["text"]==expected,(case,m)
                        assert published==[expected] and len(new_native)==1 and built[-1]==expected
                        last=next(row for row in reversed(new_native[0]) if row["role"]=="assistant")
                        assert "\n".join(last["text"])==expected,(case,last)
                        if wrote:
                            assert result["result"]["new_messages"][-1]["parts"][0]["payload"]["Text"]["text"]=="different checkpoint text"
                        expected_proj=[expected] if optimized else built
                    assert new_projections==expected_proj,(case,new_projections,expected_proj)
                    native.extend(new_native)
                    accepted+=len(new_native);projections+=len(new_projections)
                child.stdin.close()
                assert child.wait(timeout=14)==0 and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (root/"external").exists()
        assert (steps,effects,accepted)==(19,9,6),(steps,effects,accepted)
        assert projections==(6 if optimized else 17),(prefix,projections)
        data=b"".join(frames)
        signatures=json.dumps(native,ensure_ascii=False,separators=(",",":")).encode()
        print(prefix.name,provider,len(frames),len(data),hashlib.sha256(data).hexdigest(),
              "sdk",accepted,hashlib.sha256(signatures).hexdigest(),"samples",steps,"calls",effects,"joins",projections,flush=True)
        return data,signatures

if __name__=="__main__":
    for provider in ("openai-codex","opencode-go"):
        traces=[run(path,provider) for path in sys.argv[1:]]
        assert len(traces)==2 and traces[0]==traces[1]
