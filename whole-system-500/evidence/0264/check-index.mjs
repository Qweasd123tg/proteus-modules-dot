// Only pinned public package bytes, synthetic live data and inert services. No worker, account, or network.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { setImmediate as tick } from 'node:timers/promises';
import { readPackageCatalogSeed } from './model/opencode-provider/catalog-seed.mjs';
import { createNativeRuntime as old } from './model/opencode-provider/runtime.mjs';
import { createNativeRuntime as indexed } from './model/opencode-provider/runtime-after.mjs';
globalThis.fetch=()=>{throw Error('offline')};
const digest = data=>createHash('sha256').update(JSON.stringify(data)).digest('hex');
const sizes={'opencode-go':33,opencode:114};
const signal=()=>new AbortController().signal;
const input=Object.create(null);
for (const [provider,count] of Object.entries(sizes)){
 const seed=await readPackageCatalogSeed(provider,signal());
 const rows=Object.values(seed[provider].models);
 assert.equal(rows.length,count);
 assert.equal(new Set(rows.map(m=>m.id)).size,count);
 assert(rows.every(m=>!Object.keys(m.experimental?.modes??{}).length));
 assert(rows.every(m=>m.modalities.input.includes('text') && m.modalities.output.includes('text') && m.limit.context>0 && m.limit.output>0));
 input[provider]=rows;
}
// IDs, names, order, status, modes, tools and limits from the real, hash-checked package.
// Distinct synthetic effort/description fields deliberately identify which side wins.
function project(provider, raw, i, live=false) {
 const effort=(live?'remote-':'local-')+i;
 return {
   id:raw.id,providerID:provider,name:live?'display '+i:raw.name,
   enabled:!live||i%5!==2,status:live&&i%4===2?'deprecated':raw.status??'active',
   capabilities:{input:raw.modalities.input.slice(),output:raw.modalities.output.slice(),tools:raw.tool_call},
   limit:{...raw.limit,output:live?i+77:raw.limit.output},variants:[{id:effort}],
   settings:{reasoningEffort:effort},
 };
}
function snap(provider,models,kind){return {info:{id:provider,package:'inert'},models,environment:[kind]}}
function fixture(provider){
 const stub={
  clock:0,reads:0,loads:0,live:0,refresh:0,
  liveRows:input[provider].map((raw,i)=>project(provider,raw,i,true)).reverse(),
  async open({source,replacements},abort){
    assert.equal(source.fetch,false);
    const packaged=source.file==='proteus:opencode:packaged-model-catalog';
    const fs=replacements.find(x=>x.kind==='fs');
    assert.equal(!!fs,packaged);
    let snapshots;
    if(packaged){
      assert.equal(source.snapshot,false);
      const raw=fs.value.readJson(source.file);
      const rows=Object.values(raw[provider].models);
      assert.deepEqual(rows,input[provider]);
      stub.loads++;
      const models=rows.map((data,i)=>project(provider,data,i));
      if(stub.instrument)for(const m of models){
        const id=m.id;
        Object.defineProperty(m,'id',{get(){stub.reads++;return id},enumerable:true,configurable:true});
      }
      const value=snap(provider,models,'package');
      if(stub.edit)stub.edit(value);
      stub.pack=value;
      snapshots=[value];
      if(stub.gate){const pending=stub.gate;pending.opened.resolve();await pending.release.promise;}
    }else{
      stub.live++;
      snapshots=stub.empty?[]:[snap(provider,stub.liveRows,'live')];
    }
    return {
     *refresh(force){assert.equal(packaged,false);assert.equal(force,false);stub.refresh++;},
     *get(){return snapshots},
    };
  },
  new(runtime,config={},deps={}) {
    globalThis.fixture=stub;
    return runtime({provider,...config},{now:()=>stub.clock,...deps});
  },
 };
 return stub;
}
async function warm(runtime,provider){
 const f=fixture(provider);f.instrument=true;
 const rt=f.new(runtime),sig=signal(),rows=input[provider],n=rows.length;
 // Make ordering, visibility and source differences observable.
 const catalog=await rt.catalog(sig);
 assert.equal(f.loads,1);assert.equal(f.live,1);
 assert.deepEqual(catalog.models,rows.map((row,i)=>({
   id:row.id,display_name:'display '+i,description:null,
   hidden:i%5===2||i%4===2||row.status==='deprecated',
   reasoning_efforts:['local-'+i],default_reasoning_effort:'local-'+i
 })).reverse());
 const counts={};
 async function probes(name,fn){
   f.reads=0;await fn();counts[name]=f.reads;
 }
 await probes('catalog',async()=>{for(let k=0;k<16;k++)assert.deepEqual(await rt.catalog(sig),catalog)});
 await probes('describe',async()=>{for(const row of rows)assert.equal((await rt.describe(row.id,sig)).capabilities.max_output_tokens,row.limit.output)});
 await probes('resolve',async()=>{for(const [i,row] of rows.entries()){
   const {model,modelInfo}=await rt.resolve(row.id,'local-'+i,undefined,sig);
   assert.equal(model.id,row.id);assert.equal(model.effort,'local-'+i);assert.equal(modelInfo.name,row.name);
 }});
 await probes('generation',async()=>{for(const row of rows)assert.deepEqual(await rt.environment(sig,row.id),['package'])});
 assert.equal(f.loads,1);assert.equal(f.live,1);assert.equal(f.refresh,1);
 const scan=n*(n+1)/2;
 assert.deepEqual(counts,runtime===old?{catalog:n*16,describe:scan,resolve:scan+n,generation:scan}:{catalog:0,describe:0,resolve:n,generation:0});
 // Description and live discovery can return mutable projections, not the private ID key.
 const chosen=rows[0].id;
 const m=await rt.resolve(chosen,'local-0',undefined,sig);
 m.modelInfo.id='changed-outside';
 catalog.models.length=0;
 assert.equal((await rt.describe(chosen,sig)).capabilities.max_output_tokens,rows[0].limit.output);
 const again=await rt.catalog(sig);
 assert.equal(again.models.length,n);
 f.clock=300001;f.liveRows.reverse();
 const refreshed=await rt.catalog(sig);
 assert.deepEqual(refreshed.models.map(m=>m.id),rows.map(m=>m.id));
 assert.equal(f.loads,1);assert.equal(f.live,2);assert.equal(f.refresh,2);
 return {counts,hash:digest([again,refreshed])};
}
for(const p of Object.keys(sizes)){
 const before=await warm(old,p);const after=await warm(indexed,p);
 assert.equal(before.hash,after.hash);
 console.log(JSON.stringify({provider:p,size:sizes[p],before:before.counts,after:after.counts,hash:after.hash}));
}

async function edges(runtime,provider) {
 const result=[];
 const sig=signal(),rows=input[provider],id=rows[0].id;
 async function check(name,fn,re){
   try {const value=await fn();assert(!re,name+' should fail');result.push([name,'ok',value]);return value}
   catch(e){if(!re)throw e;assert.match(e.message,re);result.push([name,'error',e.name,e.message])}
 }
 {
   const f=fixture(provider),rt=f.new(runtime);f.empty=true;
   await check('prepare exact before live',()=>rt.describe(id,sig));
   assert.equal(f.live,0);
   const values=await check('retained package on empty live',()=>rt.catalog(sig));
   assert.deepEqual(values.models.map(x=>x.id),rows.map(x=>x.id));
   assert.equal(values.models[0].display_name,rows[0].name);
   assert.deepEqual(await check('generation retained',()=>rt.environment(sig)),['package']);
   assert.equal(f.live,1);assert.equal(f.loads,1);
 }
 {
   const f=fixture(provider),rt=f.new(runtime);f.empty=true;
   await check('empty discovery before seed',()=>rt.catalog(sig),/provider is absent/);
   assert.equal(f.loads,0);
   f.empty=false;
   await check('generation missing id',()=>rt.environment(sig));
   assert.equal(f.loads,0);
   f.liveRows.unshift({...project(provider,rows[0],0,true),id:'only.live'});
   await check('live only',()=>rt.describe('only.live',sig));
   await check('live effort fallback',()=>rt.resolve('only.live','remote-0',undefined,sig));
   await check('unknown',()=>rt.describe('unknown',sig),/model unavailable/);
   await check('wrong effort',()=>rt.resolve(id,'remote-0',undefined,sig),/Unsupported/);
   assert.deepEqual(await check('unknown environment',()=>rt.environment(sig,'unknown')),['live']);
   const rowsOut=await check('live effort choice',()=>rt.catalog(sig));
   assert.deepEqual(rowsOut.models[0].reasoning_efforts,['remote-0']);
   assert.deepEqual(rowsOut.models.at(-1).reasoning_efforts,['local-0']);
 }
 {
   const f=fixture(provider),rt=f.new(runtime);
   const m=await rt.resolve(id,'local-0',undefined,sig);
   // A returned shallow copy aliases nested limits, not the package ID; chat must be re-evaluated.
   const prior=m.modelInfo.limit.output;
   m.modelInfo.limit.output=0;
   assert.equal((await check('zero after projection',()=>rt.describe(id,sig))).capabilities.max_output_tokens,77);
   const chosen=await check('zero -> live reasoning',()=>rt.catalog(sig));
   assert.deepEqual(chosen.models.at(-1).reasoning_efforts,['remote-0']);
   m.modelInfo.limit.output=prior;
   assert.equal((await check('restore nested limit',()=>rt.describe(id,sig))).capabilities.max_output_tokens,prior);
 }
 for(const [label,edit] of [
   ['provider',m=>m.providerID='other'], ['input',m=>m.capabilities.input=[]], ['output',m=>m.capabilities.output=[]],
   ['zero',m=>m.limit.output=0], ['context',m=>m.limit.context=0],
 ]){
   const f=fixture(provider),rt=f.new(runtime);
   f.edit=v=>edit(v.models[0]);
   assert.equal((await check('unsupported package '+label,()=>rt.describe(id,sig))).capabilities.max_output_tokens,77);
   const out=await check('unsupported catalog '+label,()=>rt.catalog(sig));
   assert.deepEqual(out.models.at(-1).reasoning_efforts,['remote-0']);
   edit(f.liveRows.at(-1));
   await check('unsupported everywhere '+label,()=>rt.describe(id,sig),label==='provider'?/model unavailable/:/canonical chat/);
   assert.deepEqual(await check('unsupported environment '+label,()=>rt.environment(sig,id)),['live']);
 }
 {
   const f=fixture(provider),rt=f.new(runtime);
   f.liveRows.forEach(m=>m.limit.context=0);
   assert.deepEqual(await check('no eligible discoveries',()=>rt.catalog(sig)),{models:[]});
   assert.equal(f.loads,0);
 }
 for(const [label,edit,re] of [
   ['duplicate',v=>v.models.at(-1).id=v.models[0].id,/catalog identity/],
   ['blank',v=>v.models[0].id='   ',/catalog identity/],
   ['absent',v=>v.info.id='other',/provider is absent/],
   ['bytes',v=>v.note='x'.repeat(4*1024*1024),/retention budget/],
   ['nodes',v=>v.note=new Array(65536).fill(0),/retention budget/],
   ['depth',v=>{let x=v;for(let i=0;i<70;i++)x=x.note={}},/retention budget/],
 ]){
   const f=fixture(provider),rt=f.new(runtime);f.edit=edit;
   await check('seed rejects '+label,()=>rt.describe(id,sig),re);
   assert.equal(f.live,0);
   f.edit=undefined;
   await check('seed recovers '+label,()=>rt.describe(id,sig));
   assert.equal(f.loads,2);
 }
 for(const key of ['models_file','models_url']){
   const f=fixture(provider),rt=f.new(runtime,{[key]:'inert'});
   assert.equal((await check('explicit '+key,()=>rt.describe(id,sig))).capabilities.max_output_tokens,77);
   assert.deepEqual((await check('explicit listed '+key,()=>rt.catalog(sig))).models.at(-1).reasoning_efforts,['remote-0']);
   assert.equal(f.loads,0);assert.equal(f.refresh,key==='models_file'?0:1);
 }
 {
   const f=fixture(provider);
   let count=0;
   const rt=f.new(runtime,{}, {loadSnapshots:async function(){count++;return [snap(provider,f.liveRows,'custom')]}});
   assert.equal((await check('injected',()=>rt.describe(id,sig))).capabilities.max_output_tokens,77);
   f.liveRows.at(-1).id='changed';f.liveRows.reverse();
   await check('injected old key',()=>rt.describe(id,sig),/unavailable/);
   assert.equal((await check('injected new key',()=>rt.catalog(sig))).models[0].id,'changed');
   await check('injected new lookup',()=>rt.resolve('changed','remote-0',undefined,sig));
   assert.equal(count,1);assert.equal(f.loads,0);assert.equal(f.live,0);
   f.clock=300000;f.liveRows[1].id='changed';
   await check('injected duplicate refresh',()=>rt.catalog(sig),/identity/);
   f.liveRows[1].id='other';
   await check('injected recovery',()=>rt.catalog(sig));
   assert.equal(count,3);
 }
 for(const abandon of [true,false]){
   const f=fixture(provider),rt=f.new(runtime);
   const ac=new AbortController(), other=new AbortController();
   const g=f.gate={opened:Promise.withResolvers(),release:Promise.withResolvers()};
   const p=check('abort one '+abandon,()=>rt.describe(id,ac.signal),/stop-one/);
   const q=check('second '+abandon,()=>rt.describe(rows[1].id,other.signal),abandon?/stop-two/:null);
   await g.opened.promise;
   ac.abort(Error('stop-one'));
   if(abandon)other.abort(Error('stop-two'));
   await p;
   if(abandon)await q;
   f.gate=undefined;g.release.resolve();await q;await tick();
   await check('valid after cancel '+abandon,()=>rt.describe(id,sig));
   assert.equal(f.loads,abandon?2:1);assert.equal(f.live,0);
   await check('canceled cached '+abandon,()=>rt.describe(id,ac.signal),/stop-one/);
 }
 return result;
}
for(const p of Object.keys(sizes)){
 const before=await edges(old,p),after=await edges(indexed,p);
 assert.deepStrictEqual(after,before);
 assert.equal(JSON.stringify(after),JSON.stringify(before));
 console.log(JSON.stringify({edges:p,scenarios:after.length,errors:after.filter(x=>x[1]==='error').length,bytes:Buffer.byteLength(JSON.stringify(after)),hash:digest(after)}));
}
