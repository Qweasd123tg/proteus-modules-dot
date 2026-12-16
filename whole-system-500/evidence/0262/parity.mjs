import assert from "node:assert/strict";
import {createHash} from "node:crypto";
const variant = process.argv[2];
assert(["clean","stack"].includes(variant));
const base = "./"+variant+"/";
async function load(which) {
    const root=base+which+"/";
    const {canonicalAnswer}=await import(root+"model/pi-provider/response.mjs");
    const {assistant}=await import(root+"components/pi-runtime-js/messages.mjs");
    const {NativeResponseCollector}=await import(root+"model/opencode-provider/response.mjs");
    return {canonicalAnswer,assistant,NativeResponseCollector};
}
const a=await load("before"),b=await load("after");
const counters={pi:0,piOK:0,piFailed:0,piRoundTrips:0,opaque:0,piDuplicateIDs:0,
    oc:0,ocOK:0,ocFailed:0,ocFrames:0,ocLate:0,ocReversed:0,ocNoTerminal:0,
    records:0,calls:0,parts:0,rawUTF8:0};
const sha=createHash("sha256"),model={provider:"local",api:"fixture",id:"fixture"};
function fail(e) {
    if(e instanceof assert.AssertionError) throw e;
    return [e.name,e.code,e.message,e.classification];
}
function inspect(r,provider,frames,count) {
    const [msg]=r.messages; assert.equal(r.messages.length,1);
    assert.equal(msg.role,"Assistant");
    const native=msg.metadata[provider+"_native"].parts;
    assert.equal(msg.parts.length,native.length);
    const ids=new Set(),calls=[];
    for(const [i,p] of msg.parts.entries()){
        assert.match(p.part_id,/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/);
        assert(!ids.has(p.part_id));ids.add(p.part_id);
        p.part_id="uuid-"+i; // Rename only freshly generated canonical IDs once; shared references keep the same names.
        const payload=p.payload;
        assert.equal(p.scope,"conversation");assert.equal(p.provenance,"model");
        assert.equal(Object.keys(payload).length,1);
        if (payload.ToolCall) calls.push(payload.ToolCall.call);
        if (provider==="pi" && payload.Opaque) {
            assert.deepEqual(native[i],{}); if(count)counters.opaque++;
        }
        if (provider==="opencode") assert.equal(native[i].type,payload.ToolCall?"tool-call":payload.Reasoning?"reasoning":"text");
    }
    assert.equal(calls.length,r.tool_calls.length);
    for(let i=0;i<calls.length;i++)assert.strictEqual(calls[i],r.tool_calls[i]);
    if(count){counters.calls+=calls.length;counters.parts+=msg.parts.length;counters.records++}
    if(provider==="pi"){
        assert(!Object.hasOwn(msg.metadata.pi_native.header,"content"));
        if(count && new Set(calls.map(c=>c.id)).size!==calls.length)counters.piDuplicateIDs++;
    }else{
        const byId=new Map(calls.map(c=>[c.id,c]));
        for (const ev of frames) {
            if(ev.MessageCompleted) assert.strictEqual(ev.MessageCompleted.message,msg);
            if(ev.ToolCallFinished) assert.strictEqual(ev.ToolCallFinished.call,byId.get(ev.ToolCallFinished.call.id));
            if(ev.Usage) assert.strictEqual(ev.Usage.usage,r.usage);
        }
        const emitted=frames.filter(v=>v.ToolCallFinished).map(v=>v.ToolCallFinished.call.id);
        if(count && emitted.length===calls.length && emitted.some((id,i)=>id!==calls[i].id)) counters.ocReversed++;
    }
}
function check(x,y,where) {
    assert.deepStrictEqual(y,x,where);
    const bytes=JSON.stringify(x);assert.equal(JSON.stringify(y),bytes,where);
    counters.rawUTF8+=Buffer.byteLength(bytes);
    sha.update(bytes).update("\n");
}
const piUsage={input:7,cacheRead:2,cacheWrite:1,output:5,reasoning:4,totalTokens:15};
const piBlocks=[
    {type:"text",text:"",signature:"blank"},
    {type:"text",text:"A \n🌿",providerMetadata:{quality:2},other:null},
    {type:"thinking",thinking:"Z",thinkingSignature:"s",other:[[42]]},
    {type:"thinking",redacted:true,thinking:"opaque",secretMarker:"inert",extra:{sig:true}},
    {type:"toolCall",id:"same",name:"symbolic",arguments:{n:1},providerExecuted:false,namespace:"fixture"},
    {type:"toolCall",id:"same",name:"symbolic2",arguments:[2,"x"],other:{x:true}}
];
const pmsg=(content,reason="toolUse",usage=piUsage)=>({
    role:"assistant",content,model:model.id,provider:model.provider,api:model.api,stopReason:reason,
    usage,responseId:"reply",timestamp:0,flags:{extra:true},endTurn:reason==="stop"
});
function project({canonicalAnswer,assistant},msg,count) {
    const w=structuredClone(msg);
    try {
        const r=canonicalAnswer(w,"pi");
        assert.deepStrictEqual(w,msg);
        inspect(r,"pi",[],count);
        const [primary]=r.messages;
        for(let i=0;i<primary.parts.length;i++){
            const block=msg.content[i],extra=primary.metadata.pi_native.parts[i],p=primary.parts[i].payload;
            if(p.Opaque) {assert.notStrictEqual(p.Opaque.data,w.content[i]);assert.deepStrictEqual(p.Opaque.data,block)}
            else {
                const {type,text,thinking,thinkingSignature,id,name,arguments:args,...unknown}=block;
                assert.deepEqual(extra,unknown);
            }
        }
        const back=assistant(r,model);
        if(count){counters.piOK++;counters.piRoundTrips++}
        return {r,back};
    }catch(e){if(count)counters.piFailed++;return {error:fail(e)}}
}
function pi(msg){
    const x=project(a,msg,true),y=project(b,msg,false);
    check(x,y,"pi_"+counters.pi++);
}
for(const reason of ["stop","length","toolUse","other",null]){
    for(const x of piBlocks)for(const y of piBlocks)for(const z of piBlocks)pi(pmsg([x,y,z],reason));
}
for(const usage of [{},null,{...piUsage,reasoning:0},{...piUsage,output:null}])pi(pmsg(piBlocks,"toolUse",usage));
for(const p of [null,{},pmsg([]),pmsg([null]),pmsg([{}]),pmsg([piBlocks[1],{type:"unknown"}]),pmsg(null),pmsg(Array.from({length:2400},(_,i)=>piBlocks[i%6]))])pi(p);
assert(counters.piOK>1000 && counters.piFailed>=5 && counters.piDuplicateIDs>0 && counters.opaque>0);

const ocUsage={inputTokens:7,outputTokens:6,cacheReadInputTokens:2,cacheWriteInputTokens:1,reasoningTokens:3,providerMetadata:{tag:"count"}};
const end=(reason,usage=ocUsage)=>({type:"finish",reason:{normalized:reason,raw:"fixture"},usage,providerMetadata:{scope:"end"}});
const te=(id,text="x")=>({type:"text-end",id,text,providerMetadata:{src:id}});
const re=(id,text="R")=>({type:"reasoning-end",id,text,providerMetadata:{sig:id}});
const call=(id,input={id})=>({type:"tool-call",id,name:"symbolic",input,namespace:"f",providerExecuted:false,providerMetadata:{tag:id}});
const start=id=>({type:"tool-input-start",id,name:"symbolic",namespace:"f"});
const delta=(id,text)=>({type:"tool-input-delta",id,name:"symbolic",text});
const d=(id,text)=>({type:"text-delta",id,text});
function ocProject({NativeResponseCollector},input,mode,count){
    const c=new NativeResponseCollector("oc");
    const frames=[],trace=[],w=structuredClone(input);
    let error,post,first,completed;
    for(let i=0;i<w.length;i++){
        try{
            const ev=w[i];
            let out;
            if(mode==="stream")out=c.accept(ev,true);
            else if(mode==="accumulate")out=c.accept(ev,false);
            else if(mode==="push")out=c.push(ev);
            else if(mode==="final"||i%2===0){out=c.acceptFinal(ev);assert.equal(out,undefined)}
            else out=c.accept(ev,true);
            trace.push([i,c.started,out?.length,c.blocks.size,c.completedMessages.length]);
            if(out!==undefined)frames.push(...out);
        }catch(e){first=e;error=fail(e);trace.push([i,c.started,"failed",c.blocks.size,c.completedMessages.length]);break}
    }
    if(count)counters.ocFrames+=frames.length;
    if(mode==="final")assert.equal(frames.length,0);
    assert.deepStrictEqual(w,input);
    try{
        const r=c.finish();
        assert.strictEqual(c.finish(),r);assert.strictEqual(c.completedMessages,r.messages);assert.equal(c.blocks.size,0);
        inspect(r,"opencode",frames,count);
        if(!error) {
            assert.throws(()=>c.push({type:"step-start"}),/continued after finish/);
            assert.strictEqual(c.finish(),r);if(count)counters.ocLate++;
        }
        if(count)counters.ocOK++;
        completed=r;
    }catch(e){
        if(first){ if(first instanceof TypeError && mode!=="push") {assert.equal(e.code,"OPENCODE_PREMATURE_EOF"); assert.equal(c.failure,undefined);} else assert.strictEqual(e,first); }
        if(!first&&count)counters.ocNoTerminal++;
        post=fail(e);if(count)counters.ocFailed++;
        assert.equal(c.completedMessages.length,0);
    }
    return {frames,trace,error,post,completed};
}
function oc(input){
    for(const m of ["stream","accumulate","final","mixed","push"]){
        const x=ocProject(a,input,m,true),y=ocProject(b,input,m,false);
        check(x,y,m+"_"+counters.oc++);
    }
}
const baseRows=[[],[te("a")],[re("a"),te("a")],[te("a"," \t"),call("a")],
    [te("id"),re("id"),call("id"),te("two","💡"),call("two")],
    [d("s"," "),d("r","a"),d("s","xx"),te("s","xx?"),re("r","…")],
    [start("t1"),delta("t1","{}"),start("t2"),call("t2"),te("t2"),call("t1")],
    [start("t1"),re("a"),start("t2"),{type:"tool-input-end",id:"t1",name:"symbolic"},call("t2"),call("t1"),d("r","word")],
    [call("t1"),call("t1")],[start("t1"),te("x")],[te("x"),te("x")],
    [{type:"step-start"},te("z"),{type:"step-finish",usage:ocUsage,providerMetadata:{meta:[1,2]}}]];
for(const row of baseRows)for(const finish of ["stop","tool-calls","length","content-filter","unknown","error","invalid",["stop"]]) {
    for(const usage of [ocUsage,null,{outputTokens:7},{...ocUsage,inputTokens:-1}]){
        oc([...row,end(finish,usage)]);
    }
}
for(const event of [null,{},te(""),re("ok",false),call("bad",NaN),{...call("x"),providerExecuted:true},start("late"),{type:"error",classification:"fixture"},{type:"tool-input-error"}])oc([te("done"),event,end("stop")]);
oc([te("t"),end("stop"),te("late")]);oc([]);oc([te("x")]);oc([start("a"),start("a")]);
oc(Array.from({length:2000},(_,i)=>[te,re,call][i%3]("r"+i)).concat(end("tool-calls")));
assert(counters.ocOK>0&&counters.ocFailed>0&&counters.ocNoTerminal>0&&counters.ocReversed>0&&counters.ocLate>0);
console.log(JSON.stringify({variant,version:process.version,counters,sha256:sha.digest("hex")}));
