// Isolated retained heap of warmed private snapshotReader instances with one shared DTO per arm.
import {snapshotReader as before} from './model/opencode-provider/private-before.mjs';
import {snapshotReader as after} from './model/opencode-provider/private-after.mjs';
import {readPackageCatalogSeed} from './model/opencode-provider/catalog-seed.mjs';
import {setImmediate as tick} from 'node:timers/promises';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
globalThis.fetch=()=>{throw Error('offline')};
for (const [candidate,base] of [['private-before','runtime'],['private-after','runtime-after']]) {
 const read=p=>readFile(new URL('./model/opencode-provider/'+p+'.mjs',import.meta.url),'utf8');
 assert.equal(await read(candidate),(await read(base))+'\nexport {snapshotReader};\n');
}
function median(values){return values.slice().sort((a,b)=>a-b)[Math.floor(values.length/2)]}
async function gcUsed(){await tick();global.gc();await tick();global.gc();return process.memoryUsage().heapUsed}
const size=384, pairs=9;
for(const provider of ['opencode-go','opencode']) {
 const sig=new AbortController().signal;
 const raw=await readPackageCatalogSeed(provider,sig);
 const models=Object.values(raw[provider].models);
 const source={info:{id:provider},models,environment:[]};
 const load=async()=>[source],clock=()=>0;
 for (const read of [before,after]) {
   const normal=read(provider,load,clock,300000,false);
   assert.equal(await normal(sig),source);
   const p=read(provider,load,clock,Infinity,true);
   const first=await p(sig);
   assert.equal(first,await p(sig));
   assert.equal(p.retained(),source);
   if(read===after) {
     assert.equal(first.source,source);
     assert.deepEqual(Array.from(first.byId.keys()),models.map(m=>m.id));
     assert.equal(first.byId.size,models.length);
     for(const m of models)assert.equal(first.byId.get(m.id),m);
   } else assert.equal(first,source);
 }
 async function fill(read,n){
   const keepers=Array(n);
   for(let i=0;i<n;i++){
     const r=read(provider,load,clock,Infinity,true);
     await r(sig);
     assert.equal(r.retained(),source);
     keepers[i]=r;
   }
   globalThis.retainedReaders=keepers;
 }
 async function batch(read,n){
   globalThis.retainedReaders=undefined;
   const start=await gcUsed();
   await fill(read,n);
   const end=await gcUsed();
   for(const r of globalThis.retainedReaders)assert.equal(r.retained(),source);
   globalThis.retainedReaders=undefined;
   return Math.round((end-start)/n);
 }
 await batch(before,64);await batch(after,64);
 const pre=[],post=[],diff=[];
 for(let i=0;i<pairs;i++){
   let a,b;
   if(i%2){b=await batch(after,size);a=await batch(before,size)}
   else{a=await batch(before,size);b=await batch(after,size)}
   pre.push(a);post.push(b);diff.push(b-a);
 }
 console.log(JSON.stringify({node:process.version,provider,count:models.length,instances:size,pairs,medianBefore:median(pre),medianAfter:median(post),deltaMedian:median(diff),deltaRange:[Math.min(...diff),Math.max(...diff)],pre,post,diff}));
}
