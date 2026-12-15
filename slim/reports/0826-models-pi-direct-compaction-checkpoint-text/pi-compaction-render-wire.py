"""Installed Pi compact-and-continue worker: final checkpoint text and removed SDK decoration path."""
import hashlib, json, os, re, select, subprocess, sys, tempfile
from pathlib import Path

CODEX="openai-codex"
GO="opencode-go"
LIMIT={CODEX:272000, GO:1050000}
SHARED=("gpt-5.6-luna","gpt-6-luna")
MISSING={CODEX:"deepseek-v4.1-flash", GO:"gpt-6.1-sol"}
IDS={"workflow":"pi_loop","hook":"pi_compact","context":"pi_context"}
PRELOAD=r"""
import { registerHooks } from "node:module";
import { Socket } from "node:net";
import { appendFileSync } from "node:fs";
globalThis.fetch = Socket.prototype.connect = () => { appendFileSync("network","!"); throw Error("unexpected network") };
globalThis.__arch173Count = label => appendFileSync("summary-sdk",label+"\n");
registerHooks({load(url, context, next) {
    const name = url.match(/\/workflow\/pi-runtime\/([^/]+)\.mjs$/);
    if (name) appendFileSync("modules",name[1]+"\n");
    const data=next(url,context);
    if(!url.includes("/@earendil-works/pi-coding-agent/")||!url.endsWith("/dist/core/messages.js")) return data;
    const before=Buffer.from(data.source).toString();
    const count=label=>"\n    if (new Error().stack.split('\\n')[2]?.includes('/workflow/pi-runtime/compaction.mjs')) globalThis.__arch173Count('"+label+"');";
    const create="export function createCompactionSummaryMessage(summary, tokensBefore, timestamp) {";
    const lower="export function convertToLlm(messages) {";
    if(before.split(create).length!==2 || before.split(lower).length!==2) throw Error("SDK probe lost");
    return {...data,source:before.replace(create,create+count("summary-row")).replace(lower,lower+count("generic-lower"))};
}});
"""
UUID=re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b')
def binding(slot,config):
    return dict(slot=slot,module_id=IDS[slot],contract_version="v1",composition="ordered_many" if slot=="hook" else "select_one",
                module_config=config,host_features=["hook_shared_context_messages_v1"] if slot=="hook" else [])
def configured(slot,provider):
    return binding(slot,dict(catalog_provider=provider) if provider else {})
def msg(n,text,role="User"):
    return dict(id="m"+str(n),role=role,name=None,tool_call_id=None,phase=None,metadata=None,
                parts=[dict(part_id="p"+str(n),provenance="user" if role=="User" else "model",scope="conversation",payload={"Text":{"text":text}})])
PREFIX="The conversation history before this point was compacted into the following summary:\n\n<summary>\n"
SUFFIX="\n</summary>"
SAMPLE="Первый пункт 🧩\n<summary>行</summary>\nтабуляция: ✓"
LAST=msg(10,"last user message")
HISTORY=[msg(n,("line "+str(n)+"\n")*2400,"User" if n%2==0 else "Assistant") for n in range(10)]+[LAST]
def trial(prefix,exports,mode):
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
        pre=home/"monitor.mjs"; pre.write_text(PRELOAD)
        env=dict(PATH=os.environ['PATH'],LANG="C.UTF-8",HOME=tmp,PI_OFFLINE="1",TZ="UTC",PI_CODING_AGENT_DIR=tmp+"/pi",
                 NODE_OPTIONS="--import="+pre.as_uri(),XDG_DATA_HOME=tmp+"/data",XDG_CONFIG_HOME=tmp+"/cfg",XDG_CACHE_HOME=tmp+"/cache")
        ids={};routing=set();frames=[];runs=compressed=skipped=missing=chron_ok=chron_bad=chron_cancel=0
        with (home/"stderr").open("wb") as err,subprocess.Popen([prefix/"bin/proteus-pi-module"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,env=env,cwd=tmp,bufsize=0) as child:
            def write(**kw):
                child.stdin.write(json.dumps(dict(jsonrpc="2.0",**kw)).encode()+b"\n")
                child.stdin.flush()
            def read():
                assert select.select([child.stdout],[],[],25)[0],"timeout"
                raw=child.stdout.readline()
                assert raw,(home/"stderr").read_text()[-240:]
                frames.append(UUID.sub(lambda m:ids.setdefault(m[0],"<v"+m[0][14]+"-"+str(len(ids))+">"),raw.decode()))
                return json.loads(raw)
            def call(slot,method,params,ref,limit,cancel=False):
                rid="h:2:"+str(len(frames))
                lineage=dict(root_invocation_id=rid,parent_invocation_id=None,depth=0)
                write(id=rid,method=method,params={"lineage":lineage,"params":params,"export":dict(slot=slot,module_id=IDS[slot])})
                calls=[]
                while True:
                    data=read()
                    if data["id"]==rid:return data,calls
                    assert data["params"]["invocation_id"]==rid
                    m=data["method"];args=data["params"]["params"];calls.append(m)
                    answer=dict(messages=[msg(11,SAMPLE if slot=="hook" else "ok","Assistant")],tool_calls=[],
                                finish_reason="Stop",usage=dict(input_tokens=4,output_tokens=3))
                    if m=="host.model.complete":
                        assert slot=="hook" and args["request"]["model"]==ref and args["request"]["tools"]==[]
                        canonical_instructions=args["request"]["instructions"]
                        assert canonical_instructions and all(list(item)==["kind","priority","text"] and
                            item["priority"]==100 and item["kind"]=="System" for item in canonical_instructions),canonical_instructions
                        key=args["request"]["cache"]["routing_key"]
                        assert UUID.fullmatch(key) and key[14]=="7" and key not in routing
                        routing.add(key)
                        if cancel:
                            assert len(calls)==1
                            write(method="$/cancelRequest",params=dict(invocation_id=rid,cause="user"))
                        out=answer
                    elif m=="host.events.emit":out={}
                    elif m=="host.context.build":out={"chunks":[]}
                    elif m=="host.tools.select":out={"output":{"tools":[]}}
                    elif m=="host.context.prepare":
                        assert args["input"]["window_tokens"]==limit and args["input"]["request"]["model"]==ref
                        out={"output":{"changed":False,"messages":args["input"]["messages"]},"target":None}
                    elif m=="host.model.stream.start":
                        assert args["request"]["model"]==ref and args["request"]["limits"]==dict(max_input_tokens=limit,max_output_tokens=128000)
                        out=dict(stream_id="fake")
                    elif m=="host.model.stream.next":out=dict(type="response",response=answer)
                    elif m=="host.history.checkpoint":out=dict(revision=None)
                    else:raise AssertionError(m)
                    write(id=data["id"],result=out)
            try:
                write(id="h:2:0",method="initialize",params=dict(component_id="fixture",protocol_version="proteus.component/v1",exports=exports))
                hello=read()
                if mode=="reject":
                    assert hello["error"]==dict(message="Invalid Pi export binding",code=-32602),hello
                else:
                    assert [e["module_id"] for e in hello["result"]["exports"]]==[e["module_id"] for e in exports],hello
                    if mode=="pair":
                        for b in exports:
                            provider=b["module_config"].get("catalog_provider",CODEX)
                            limit=LIMIT[provider]
                            if b["slot"]=="hook":
                                ref=dict(provider="fixture-export",model=SHARED[0])
                                # Chronological validation stops this row at its first ToolResult.
                                payload=dict(ToolResult=dict(result=dict(call_id="synthetic-call",output="local",ok=True,error=None,metadata=None,content=[])))
                                row=msg("chronological","fixture","Assistant")
                                row["parts"][0]["payload"]=payload
                                row["parts"].append(dict(part_id="ignore-after-result",scope="conversation",
                                    provenance="model",payload={"AfterResultIsNotConsumed":{}}))
                                malformed=msg("bad","fixture","User")
                                malformed["parts"][0]["payload"]={"UnknownBeforeResult":{}}
                                cases=[([row],False),([row,malformed],True),([malformed,row],True),([row],False)]
                                for history,bad in cases:
                                    args=dict(event=dict(event="before_context",input=dict(reason="pi_before_sampling",
                                        request=dict(model=ref,reasoning={"effort":"high"}),token_estimate=500,messages=history),
                                        output=dict(messages=history,user_message_replacements=[],changed=False)))
                                    out,calls=call("hook","hook.invoke",args,ref,limit)
                                    assert not calls,(history,calls)
                                    if bad:
                                        assert out["error"]==dict(code=-32000,message="Unsupported Pi message part: UnknownBeforeResult"),out
                                        chron_bad+=1
                                    else:
                                        assert out["result"]["result"]==dict(action="continue"),out
                                        chron_ok+=1
                                cancel_args=dict(event=dict(event="before_context",input=dict(reason="pi_before_sampling",
                                    request=dict(model=ref,reasoning={"effort":"high"}),token_estimate=limit+1,messages=HISTORY),
                                    output=dict(messages=HISTORY,user_message_replacements=[],changed=False)))
                                canceled,calls=call("hook","hook.invoke",cancel_args,ref,limit,cancel=True)
                                assert calls==["host.model.complete"] and canceled["error"]["code"]==-32800,canceled
                                chron_cancel+=1
                            for model in [*SHARED,MISSING[provider]]:
                                ref=dict(provider="pi_codex",model=model)
                                reasoning=dict(effort="high",summary=True)
                                bad=model not in SHARED
                                if b["slot"]=="workflow":
                                    runtime=dict(model_ref=ref,instructions=[],reasoning=reasoning)
                                    res,calls=call("workflow","run",dict(task=dict(cwd="/work",text="synthetic"),history=[LAST],runtime=runtime),ref,limit)
                                    if bad:
                                        assert not calls and res["result"]["status"]=="error" and provider+"/"+model in res["result"]["failure"]["message"]
                                        missing+=1
                                    else:
                                        assert res["result"]["result"]["output"]["text"]=="ok" and calls.count("host.model.stream.start")==1
                                        runs+=1
                                else:
                                    trigger=limit-16384
                                    for hint in ([0] if bad else [trigger,trigger+1,300000]):
                                        shared=hint==300000
                                        args=dict(event=dict(event="before_context",input=dict(reason="pi_before_sampling",
                                            request=dict(model=ref,reasoning=reasoning),token_estimate=hint,messages=HISTORY if shared else []),
                                            output=dict(messages=[] if shared else HISTORY,user_message_replacements=[],changed=False)))
                                        if shared:args["reuse_input_messages"]=True
                                        res,calls=call("hook","hook.invoke",args,ref,limit)
                                        if bad:
                                            assert not calls and res["error"]["code"]==-32000 and provider+"/"+model in res["error"]["message"]
                                            missing+=1
                                        elif hint<=trigger:
                                            assert not calls and res["result"]["result"]==dict(action="continue")
                                            skipped+=1
                                        else:
                                            result=res["result"]["result"]
                                            assert result["action"]=="context_preparation" and calls and set(calls)=={"host.model.complete"}
                                            out=result["output"]
                                            assert out["trigger_tokens"]==trigger and out["original_token_estimate"]==hint
                                            assert out["messages"][-1]==LAST and SAMPLE in out["summary"],out["summary"]
                                            first=out["messages"][0]
                                            assert first["role"]=="User" and first["parts"][0]["provenance"]=="compactor",first
                                            assert first["parts"][0]["payload"]=={"Text":{"text":PREFIX+out["summary"]+SUFFIX}},first
                                            native=first["metadata"]["pi_compaction"]
                                            assert native["summary"]==out["summary"] and isinstance(native["tokensBefore"],int),native
                                            assert native["firstKeptEntryId"] in {m["id"] for m in HISTORY},native
                                            compressed+=1
                child.stdin.close();assert child.wait(timeout=12)==int(mode=="reject") and not child.stdout.read()
            finally:
                if child.poll() is None:child.kill()
        assert not (home/"network").exists()
        loaded=set((home/"modules").read_text().splitlines())
        split=(prefix/"share/pi-runtime/workflow/pi-runtime/binding.mjs").is_file()
        if split and mode!="pair":
            context={"binding","context"}
            if (prefix/"share/pi-runtime/workflow/pi-runtime/sdk-context.mjs").is_file():context.add("sdk-context")
            assert loaded-{"catalogs"}==({"binding"} if mode=="reject" else context),loaded
        assert len(routing)==2*compressed+chron_cancel
        probe=(home/"summary-sdk").read_text().splitlines() if (home/"summary-sdk").exists() else []
        expected=["summary-row","generic-lower"]*compressed if not prefix.name.endswith("edit") else []
        assert probe==expected,(prefix.name,mode,probe,expected)
        return "".join(frames).encode(),(runs,compressed,skipped,missing,chron_ok,chron_bad,chron_cancel),loaded,len(probe)

def all_tests(prefix):
    prefix=Path(prefix).resolve()
    transcript=hashlib.sha256()
    stats=[0]*7;n=length=frames=intermediates=0
    cases=[([configured("workflow",a),configured("hook",b)],"pair") for a,b in [(None,None),(CODEX,GO),(GO,CODEX),(GO,GO)]]
    cases+=[([binding("context",{})],"context")]
    cases+=[([binding(slot,{"catalog_provider":value})],"reject") for slot,value in
            [("workflow","other"),("hook",[GO]),("workflow",None),("hook","constructor"),("context",CODEX)]]
    for exports,mode in cases:
        data,counts,loaded,probe=trial(prefix,exports,mode)
        intermediates+=probe
        if mode=="context": print(prefix.name,"context",sorted(loaded),flush=True)
        n+=1;length+=len(data);frames+=data.count(b"\n");transcript.update(data)
        stats=[x+y for x,y in zip(stats,counts)]
    assert stats==[8,12,12,8,8,8,4],stats
    summary=[n,*stats,frames,length,transcript.hexdigest()]
    print(prefix.name,*summary,"decorate-calls",intermediates,flush=True)
    return summary
if __name__=="__main__":
    assert len(sys.argv)>=3
    runs=[all_tests(prefix) for prefix in sys.argv[1:]]
    assert all(x==runs[0] for x in runs[1:])
