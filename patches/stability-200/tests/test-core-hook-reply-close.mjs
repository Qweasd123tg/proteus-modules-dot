import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, writeFile, rm } from "node:fs/promises";
import { join, resolve } from "node:path";
import { tmpdir } from "node:os";
import { createInterface } from "node:readline";

const fixture=String.raw`
export default function setup(hooks) {
  hooks.on("after_tool",async (_event,ctx)=>{
    const timer=setInterval(()=>{},5000);
    try {
      process.stderr.write("watch ready\n");
      await new Promise((_,reject)=>{
        ctx.signal.throwIfAborted();
        ctx.signal.addEventListener("abort",()=>reject(ctx.signal.reason),{once:true});
      });
    } finally {
      clearInterval(timer);
      process.stderr.write("watch cleaned\n");
    }
  });
  hooks.on("before_model",async (_event,ctx)=>{
    try { await ctx.completeModel({fixture:true}); }
    finally {process.stderr.write("callback cleaned\n");}
  });
}
`;

async function run(worker,scenario) {
 const tmp=await mkdtemp(join(tmpdir(),"proteus-hook-reply-close "));
 await writeFile(join(tmp,"entry.mjs"),fixture);
 const child=spawn(process.execPath,[resolve(worker,"worker.mjs")],{stdio:["pipe","pipe","pipe"]});
 const stop=setTimeout(()=>child.kill(),6000), close=once(child,"close"), started=Promise.withResolvers();
 const lines=createInterface({input:child.stdout})[Symbol.asyncIterator]();
 let diagnostics="";
 child.stderr.setEncoding("utf8").on("data",part=>{
   diagnostics+=part;
   if(diagnostics.includes("watch ready\n"))started.resolve();
 });
 child.stdin.on("error",()=>{});
 const send=msg=>child.stdin.write(JSON.stringify({jsonrpc:"2.0",...msg})+"\n");
 const recv=async()=>{const r=await lines.next();assert(!r.done,diagnostics);return JSON.parse(r.value)};
 const invoke=(n,event)=> {
   const id="h:1:"+n;
   send({id,method:"hook.invoke",params:{export:{slot:"hook",module_id:"fixture"},
    lineage:{root_invocation_id:id,parent_invocation_id:null,depth:0},
    params:{event,attribution:{execution_id:"fixture",agent:null},cwd:tmp,conversation:null}}});
 };
 try {
   send({id:"h:1:0",method:"initialize",params:{protocol_version:"proteus.component/v1",component_id:"fixture",exports:[
     {slot:"hook",module_id:"fixture",contract_version:"v1",composition:"ordered_many",
      module_config:{entry:join(tmp,"entry.mjs")},host_features:[]},
   ]}});
   assert.equal((await recv()).result.component_id,"fixture");
   invoke(1,{event:"after_tool",call:{name:"fixture"},result:{output:"safe"}});
   await Promise.race([started.promise,close.then(()=>assert.fail("worker exited before hook started"))]);
   invoke(2,{event:"before_model",request:{fixture:true}});
   const callback=await recv();
   assert.equal(callback.method,"host.model.complete");
   assert.equal(callback.params.invocation_id,"h:1:2");
   if(scenario==="lost-out") {
      child.stdout.destroy();
      invoke(3,{event:"turn_started"}); // normal response detects closed reader
      const status=await close;
      return {status,diagnostics};
   }
   send({id:callback.id,result:{fixture:"successful"}});
   assert.deepEqual((await recv()).result,{result:{action:"continue"}});
   child.stdin.end();
   const r=await recv();
   assert.equal(r.id,"h:1:1");
   assert.deepEqual(r.error,{code:-32800,message:"component stdin closed"});
   return {status:await close,diagnostics};
 } finally {
   clearTimeout(stop);
   if(child.exitCode===null&&child.signalCode===null)child.kill();
   await close;
   await rm(tmp,{recursive:true,force:true});
 }
}
const [a,b]=process.argv.slice(2);
for(const p of [a,b]) {
  const normal=await run(p,"normal");
  assert.deepEqual(normal.status,[0,null]);
  assert.match(normal.diagnostics,/watch cleaned/);
  assert.match(normal.diagnostics,/callback cleaned/);
}
const previous=await run(a,"lost-out");
assert.deepEqual(previous.status,[1,null]);
assert.match(previous.diagnostics,/EPIPE/);
assert.doesNotMatch(previous.diagnostics,/watch cleaned|callback cleaned/);
const fixed=await run(b,"lost-out");
assert.deepEqual(fixed.status,[1,null]);
assert.match(fixed.diagnostics,/watch cleaned/);
assert.match(fixed.diagnostics,/callback cleaned/);
assert.doesNotMatch(fixed.diagnostics,/Unhandled 'error' event/);
console.log("actual Node hook worker: 4 process cases; real closed pipe old 0 -> new 2 finalizers; normal EOF exit0 retained");
