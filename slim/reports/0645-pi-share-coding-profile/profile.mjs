// node profile.mjs PREFIX. Installed Pi SDK, in-process workflow, no real provider or edits.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
const root=resolve(process.argv[2]);
const load=file=>import(pathToFileURL(resolve(root,"share/pi-runtime",file)));
const {createPiDefinitions,executePiTool,specFor}=await load("tool/pi-tools/adapter.mjs");
const {workflow}=await load("workflow/pi-runtime/loop.mjs");
const pin="@earendil-works/pi-coding-agent@1.5.2";
const cwd="/work", names=["read","bash","edit","write"];
const specs=createPiDefinitions(cwd).map(specFor);
assert.deepEqual(specs.map(t=>t.name),names);
assert(specs.every(t=>t.metadata["pi/package"]===pin));
const hash=createHash("sha256");
let scenarios=0,frames=0,bytes=0,edits=0,blocked=0;
const permutations=a=>a.length ? a.flatMap((e,k)=>permutations(a.toSpliced(k,1)).map(xs=>[e,...xs])):[[]];
const unsupported=["grep","find","ls","powershell","READ","other","",null,0];
for(const name of unsupported){
    // Invalid raw JSON also prevents any SDK execution if the activation check ever regresses.
    await assert.rejects(executePiTool({cwd,call:{name,raw_arguments:"("}},AbortSignal.timeout(1000)),
        {message:"Unknown Pi tool "+name});
}
const row=(role,payload,id)=>({role,phase:null,id,parts:[{part_id:"p"+id,
    provenance:role==="User"?"user":"model",scope:"conversation",payload}],metadata:null,name:null,tool_call_id:null});
async function one(provider,tools,editInput=null,wantExecute=false) {
    const namesSorted=tools.toSorted((a,b)=>names.indexOf(a.name)-names.indexOf(b.name));
    let sample,step=0,dispatched=0,bound,notes=[];
    const task={cwd,text:"test"},history=[row("User",{Text:{text:"test"}},"m1")];
    const ref=provider==="opencode-go"?{provider:"go",model:"deepseek-v4.1-flash"}:{provider:"openai_codex",model:"gpt-6.1-sol"};
    const runtime={model_ref:ref,instructions:[],reasoning:{effort:"high",summary:true}};
    const input=structuredClone(tools);
    const answer=await workflow({task,runtime,history},{
        signal:AbortSignal.timeout(10000),catalogProvider:provider,
        async hostCall(method,p){
            notes.push(JSON.stringify([method,p]));
            switch(method){
                case "host.events.emit":return {};
                case "host.context.build":return {chunks:[]};
                case "host.tools.select":return {output:{tools}};
                case "host.context.prepare":return {output:{messages:p.input.messages,changed:false},target:null};
                case "host.model.stream.start":{
                    assert.deepEqual(p.request.tools,namesSorted);
                    assert.equal(p.request.tool_choice,tools.length?"Auto":"None");
                    const call=editInput && !step?{id:"c1",name:"edit",args:structuredClone(editInput),surface:"function",raw_arguments:null}:null;
                    step++;
                    sample={messages:[row("Assistant",call?{ToolCall:{call}}:{Text:{text:"done"}},"answer"+step)],
                        tool_calls:call?[call]:[],finish_reason:call?"ToolCalls":"Stop",usage:{input_tokens:40,output_tokens:7}};
                    return {stream_id:"s"};
                }
                case "host.model.stream.next":return {type:"response",response:sample};
                case "host.history.checkpoint":
                    if(p.tool_results.length) bound=structuredClone(p.tool_results[0]);
                    return {revision:null};
                case "host.tools.execute":
                    assert.deepEqual(bound.execution_call,p.call);
                    dispatched++;
                    return {call_id:"c1",ok:true,output:"synthetic",content:[],metadata:null,error:null};
                default:throw new Error("Unexpected host method: "+method);
            }
        },
    });
    assert.equal(answer.status,"success",JSON.stringify(answer.failure));
    assert.equal(answer.result.output.text,"done");
    assert.equal(step,editInput?2:1);
    assert.deepEqual(tools,input);
    if(editInput){
        assert(bound);
        assert.equal(dispatched,wantExecute?1:0,JSON.stringify({tools,editInput,bound}));
        if(wantExecute){
            assert.deepEqual(bound.execution_call.args,{path:"note",edits:[{oldText:"a",newText:"b"}]});
            edits++;
        }else blocked++;
    }
    notes.push(JSON.stringify(answer));
    const ids=new Map();
    for(const raw of notes) {
        const text=raw.replaceAll(root,"<PREFIX>").replace(/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}/g,id=>{
            if(!ids.has(id))ids.set(id,"uid-"+ids.size);return ids.get(id);
        });
        hash.update(text+"\n");frames++;bytes+=Buffer.byteLength(text)+1;
    }
    scenarios++;
}
for(const provider of ["opencode-go","openai-codex"]) {
    const other=name=>({...specs[0],name,metadata:{"pi/prompt_snippet":"other "+name}});
    for(const tools of permutations([...specs,other("custom")])) await one(provider,tools);
    for(const tools of [[],[other("custom"),other("alt"),...specs.toReversed()],[specs[1],specs[0],other("read")]]) await one(provider,tools);
    for(const tag of [pin,pin+"x","",null,undefined]){
        const spec=structuredClone(specs[2]);
        if(tag===undefined)delete spec.metadata;else spec.metadata["pi/package"]=tag;
        const op={oldText:"a",newText:"b"};
        for (const params of [{...op},{edits:JSON.stringify([op])},{edits:op},{edits:[op]}]){
            await one(provider,[spec],{path:"note",...params},tag===pin||typeof params.edits==="object");
        }
        await one(provider,[spec],{path:"note",edits:"("},false);
    }
}
console.log(JSON.stringify({scenarios,frames,bytes,edits,blocked,unsupported:unsupported.length,sha256:hash.digest("hex")}));
