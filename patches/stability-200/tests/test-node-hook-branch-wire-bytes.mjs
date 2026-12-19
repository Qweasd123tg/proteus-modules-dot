import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createInterface } from "node:readline";

const realClone=globalThis.structuredClone;
const controller=new AbortController();
const input=(event) => ({event, attribution:{execution_id:"fixture",agent:null}, cwd:tmpdir(), conversation:null});
const payload=(event, data)=>({event,...data});
const ctxArgs={cmd:"echo fixture"};
const tool={name:"read",description:"safe fixture"};
const cases=[
 ["tool_arguments",payload("before_tool",{call:{name:"read",args:{x:1},raw_arguments:"fixture"}}),
  {action:"tool_arguments",args:ctxArgs},event=>assert.deepEqual(event.call,{name:"read",args:ctxArgs,raw_arguments:null})],
 ["tool_output",payload("after_tool",{call:{name:"read"},result:{output:"original",id:"preserve"}}),
  {action:"tool_output",output:"shortened"},event=>assert.deepEqual(event.result,{output:"shortened",id:"preserve"})],
 ["model_context",payload("before_model",{request:{messages:[{data:"old"}],instructions:["old"],model:"preserve"}}),
  {action:"model_context",messages:[{data:"new"}],instructions:["new"]},event=>assert.deepEqual(event.request,{messages:[{data:"new"}],instructions:["new"],model:"preserve"})],
 ["tool_selection",payload("before_tool_selection",{output:{tools:[tool,{name:"second"}],metadata:{old:true}}}),
  {action:"tool_selection",output:{tools:[tool],metadata:{fresh:true}}},event=>assert.deepEqual(event.output,{tools:[tool],metadata:{fresh:true}})],
 ["context_preparation",payload("before_context",{input:{messages:[{element:1}]},output:{messages:[{element:2}],changed:false}}),
  {action:"context_preparation",output:{messages:[{element:3}],changed:true}},event=>{
    assert.deepEqual(event.input.messages,[{element:1}]);assert.deepEqual(event.output.messages,[{element:3}]);
  }],
 ["block_tool",payload("before_tool",{call:{name:"read"}}),
  {action:"block_tool",reason:"fixture rejection"},()=>assert.fail("handler after block")],
 ["continue_turn",payload("before_stop",{}),
  {action:"continue_turn",reason:"fixture continuation"},()=>assert.fail("handler after continuation")],
];
const rows=()=>Array.from({length:5000},(_,i)=>({role:"User",parts:[{payload:{Text:{text:String(i)+("x".repeat(512))}}}]}));
const large=payload("before_context",{input:{messages:rows()},output:{messages:rows(),changed:false}});
const entry=String.raw`export default function setup(hook) {
  hook.on("before_context", event=>{
    if (!Object.isFrozen(event) || !Object.isFrozen(event.input.messages)) throw Error("input mutable");
    if (event.input.messages.length!==5000 || event.output.messages.length!==5000) throw Error("initial shape");
    return {action:"context_preparation",output:{messages:[{fixture:"shortened"}],changed:true}};
  });
  hook.on("before_context", event=>{
    if (!Object.isFrozen(event.output) || !Object.isFrozen(event.output.messages[0])) throw Error("candidate mutable");
    if (event.input.messages.length!==5000 || event.output.messages[0].fixture!=="shortened") throw Error("chaining broken");
  });
}`;
const preload=String.raw`const clone=globalThis.structuredClone;
let count=0;
globalThis.structuredClone=(x,...args)=>{if(x?.event==="before_context")count++;return clone(x,...args)};
process.on("exit",()=>process.stderr.write(String(count)+"\n"));`;

async function wire(folder){
 const tmp=await mkdtemp(join(tmpdir(),"proteus-hook-branches-"));
 await writeFile(join(tmp,"preload.mjs"),preload);
 await writeFile(join(tmp,"entry.mjs"),entry);
 const worker=join(folder,"worker.mjs");
 const proc=spawn(process.execPath,["--import",join(tmp,"preload.mjs"),worker],{stdio:["pipe","pipe","pipe"]});
 const closed=once(proc,"close"), watch=setTimeout(()=>proc.kill(),12000);
 const reader=createInterface({input:proc.stdout})[Symbol.asyncIterator]();
 const stderr=[];proc.stderr.on("data", c=>stderr.push(c));
 proc.stdin.on("error",()=>{});
 const write=(x)=>proc.stdin.write(JSON.stringify({jsonrpc:"2.0",...x})+"\n");
 const read=async()=>{const {done,value}=await reader.next();assert.equal(done,false);return JSON.parse(value)};
 try {
   const binding={slot:"hook",module_id:"fixture",contract_version:"v1",composition:"ordered_many", module_config:{entry:join(tmp,"entry.mjs")},host_features:[]};
   write({id:"h:1:0",method:"initialize",params:{protocol_version:"proteus.component/v1",component_id:"fixture",exports:[binding]}});
   assert.equal((await read()).result.exports[0].module_id,"fixture");
   const frames=[];
   for(let i=1;i<=4;i++){
     const id="h:1:"+i;
     const args={id,method:"hook.invoke",params:{export:{slot:"hook",module_id:"fixture"},
       lineage:{root_invocation_id:id,parent_invocation_id:null,depth:0},params:input(large)}};
     write(args);
     const raw=await reader.next();assert.equal(raw.done,false);const reply=JSON.parse(raw.value);
     assert.deepEqual(reply.result,{result:{action:"context_preparation",output:{messages:[{fixture:"shortened"}],changed:true}}});
     frames.push(raw.value);
   }
   proc.stdin.end();
   assert.deepEqual(await closed,[0,null]);
   return {frames,clones:Number(Buffer.concat(stderr).toString("utf8").trim())};
 } finally {
   clearTimeout(watch);
   if(proc.exitCode===null && proc.signalCode===null)proc.kill();
   await closed;
   await rm(tmp,{recursive:true,force:true});
 }
}
const folders=process.argv.slice(2).map(x=>resolve(x));
const versions=[];
for(const folder of folders){
 const {createHooks}=await import(pathToFileURL(join(folder,"hooks.mjs")));
 for(const [name,e,response,next] of cases) {
   const hook=createHooks();
   let first;
   hook.api.on(e.event,event=>{assert(Object.isFrozen(event));first=event;return response});
   hook.api.on(e.event,event=>{assert.notEqual(event,first);assert(Object.isFrozen(event));next(event)});
   hook.seal();
   const supplied=input(realClone(e));
   assert.deepEqual(await hook.invoke(supplied,controller.signal,()=>assert.fail("unexpected callback")), {result:response},name);
   assert.deepEqual(supplied,input(e),name);
 }
 const optionsOnly=createHooks();
 optionsOnly.api.on("after_tool",()=>assert.fail("wrong case"),{tools:["Read"]});
 optionsOnly.seal();
 assert.deepEqual(await optionsOnly.invoke(input(payload("after_tool",{call:{name:"read"},result:{output:"ok"}})),controller.signal,()=>{}),{result:{action:"continue"}});
 versions.push(await wire(folder));
}
assert.equal(versions.length,2);
assert.deepEqual(versions.map(x=>x.clones),[12,8]);
assert.deepEqual(versions[0].frames,versions[1].frames);
console.log("Subscribed hooks: 7 composition paths per variant, identical wire results; "+Buffer.byteLength(JSON.stringify(large))+"-byte event x4; whole-event copies 12 -> 8");
