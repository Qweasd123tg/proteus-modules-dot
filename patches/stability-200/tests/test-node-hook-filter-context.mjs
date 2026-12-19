import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { createInterface } from "node:readline";

const entry=String.raw`export default function setup(hooks){
 let first;
 hooks.on("after_tool", (event,ctx)=>{
   if(!Object.isFrozen(ctx)||!Object.isFrozen(ctx.conversation)||!Object.isFrozen(ctx.conversation.rows[0]))
     throw Error("snapshot not frozen");
   if(ctx.conversation.rows.length!==5000) throw Error("context missing");
   first=ctx;
   return {action:"tool_output",output:event.result.output+" first"};
 },{tools:["fixture_exact"]});
 hooks.on("after_tool", (event,ctx)=>{
   if(ctx!==first) throw Error("handler context identity changed");
   return {action:"tool_output",output:event.result.output+" second"};
 },{tools:["fixture_exact"]});
}`;
const preload=String.raw`const clone=globalThis.structuredClone;
let count=0;
globalThis.structuredClone=(value,...rest)=>{
  if(value?.fixture==="conversation-copy-count") count++;
  return clone(value,...rest);
};
process.on("exit",()=>process.stderr.write(String(count)+"\n"));`;
const conversation={fixture:"conversation-copy-count",rows:Array.from({length:5000},
 (_,i)=>({role:"User",parts:[{payload:{Text:{text:"x".repeat(580)+i}}}]}))};
const cwd=tmpdir();
async function run(path) {
 const t=await mkdtemp(join(cwd,"proteus-hook-filter-"));
 await writeFile(join(t,"entry.mjs"),entry);
 await writeFile(join(t,"preload.mjs"),preload);
 const child=spawn(process.execPath,["--import",join(t,"preload.mjs"),join(path,"worker.mjs")],{stdio:["pipe","pipe","pipe"]});
 const closed=once(child,"close"), timer=setTimeout(()=>child.kill(),15000);
 const lines=createInterface({input:child.stdout})[Symbol.asyncIterator]();
 const stderr=[];
 child.stderr.on("data",x=>stderr.push(x));
 child.stdin.on("error",()=>{});
 const send=msg=>child.stdin.write(JSON.stringify({jsonrpc:"2.0",...msg})+"\n");
 const receive=async()=>{const row=await lines.next();assert.equal(row.done,false);return row.value};
 const rows=[];
 try {
   send({id:"h:1:0",method:"initialize",params:{protocol_version:"proteus.component/v1",component_id:"fixture",exports:[
     {slot:"hook",module_id:"filter",contract_version:"v1",composition:"ordered_many",
        module_config:{entry:join(t,"entry.mjs")},host_features:[]}
   ]}});
   assert.equal(JSON.parse(await receive()).id,"h:1:0");
   for(let i=1;i<=9;i++){
     const match=i===9,id="h:1:"+i;
     send({id,method:"hook.invoke",params:{export:{slot:"hook",module_id:"filter"},
       lineage:{root_invocation_id:id,parent_invocation_id:null,depth:0},
       params:{event:{event:"after_tool",call:{name:match?"fixture_exact":"Fixture_Exact"},result:{output:"original"}},
               attribution:{execution_id:"fixture",agent:null},cwd,conversation}}});
     const row=await receive();
     assert.deepEqual(JSON.parse(row),{jsonrpc:"2.0",id,result:{result:match
       ? {action:"tool_output",output:"original first second"} : {action:"continue"}}});
     rows.push(row);
   }
   child.stdin.end();
   assert.deepEqual(await closed,[0,null]);
   return {rows,copies:Number(Buffer.concat(stderr).toString("utf8").trim())};
 } finally {
   if(child.exitCode===null&&child.signalCode===null)child.kill();
   await closed;
   clearTimeout(timer);
   await rm(t,{recursive:true,force:true});
 }
}
const [a,b]=process.argv.slice(2).map(x=>resolve(x));
const old=await run(a),updated=await run(b);
assert.deepEqual(old.rows,updated.rows);
assert.deepEqual([old.copies,updated.copies],[9,1]);
console.log(Buffer.byteLength(JSON.stringify(conversation))+"-byte conversation: 9 -> 1 whole snapshots, byte-identical wire responses");
