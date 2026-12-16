// Real JS loop and request builder; synthetic controller, detached JSON and in-process callbacks.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {contextId} from './before/workflow/opencode-runtime/projection-id.mjs';
import * as before from './before/workflow/opencode-runtime/workflow.mjs';
import * as after from './after/workflow/opencode-runtime/workflow.mjs';
globalThis.fetch=()=>{throw Error("offline")};
const binding={slot:"workflow",module_id:"opencode_loop",contract_version:"v1",composition:"select_one",module_config:{}};
const row=(id,role,prefix='')=>({id,role,phase:'turn',name:prefix+'-name',tool_call_id:null,metadata:{extra:'keep'},
 parts:[{part_id:'p'+id,scope:'conversation',provenance:role==='User'?'user':'model',payload:{Text:{text:prefix+id}}}]});
const copy=x=>JSON.parse(JSON.stringify(x));
function contextChunks(width,prefix=''){
 return Array.from({length:width},(_,i)=>({source:'opencode:instructions',path:null,content:prefix+'привет 🎐 '+i,
 render_mode:'verbatim',score:null,metadata:{contextClass:i}}));
}
async function run(mod,{broker,width,policy,steps,stop}) {
 const raw=[row('instruction','System'),row('user2',stop==='absent'?'Assistant':'User','original'),row('assistant','Assistant')];
 let history=copy(raw);
 const directContext={chunks:contextChunks(width),token_estimate:null};
 const synthetic=globalThis.__fixture={steps:0,count:steps,ocEvents:[]};
 const seen=globalThis.__measure=[],budget=[];
 let measured;
 const req={history,task:{text:"ordinary",cwd:"/synthetic"},runtime:{model_ref:{provider:"local",model:"fixture"},
    instructions:[],max_input_tokens:50000,reasoning:{effort:"high"},execution_id:"x"}};
 let index=0,prepared=0,checkpoints=0,lastId,lastEnvelope,expected,changing=false;
 const refs=new Set(),arrays=new Set(),headers=new Set(),keys=[],trace=[],signal=new AbortController();
 const ctx={signal:signal.signal,async hostCall(method,p) {
  if(method==='host.context.prepare'){
     const {token_estimate,...rest}=p.input;
     trace.push(JSON.stringify([method,{...p,input:rest}]));
     if(rest.reason==='opencode_before_sampling'){
       const {m:projected,count,delta}=seen.at(-1);
       assert.equal(token_estimate,measured==null?count+delta:Math.max(measured,count+delta));
       const prefix=projected.filter(r=>r.type==='user'&&r.id===contextId((rest.messages.find(m=>m.role==='User')?.id)+'/opencode-context'));
       if(broker&&mod===after&&width&&stop!=='absent'){
         assert.equal(prefix.length,1);
         assert.equal(prefix[0].text,directContext.chunks.map(c=>c.content).join('\n'));
         assert.deepEqual(prefix[0].files,[]);
       }else assert.equal(prefix.length,0);
       budget.push({amount:token_estimate,rows:projected.length});
     }else if(rest.reason==='context_window_exceeded'){
       assert.equal(token_estimate,budget.at(-1).amount);measured=null;
     }else assert.fail('unknown preparation reason');
  }else trace.push(JSON.stringify([method,p]));
  // A detached JSON broker does not expose request object identity. Before transport, count refs only.
  if(method==='host.model.stream.start'){
    const items=p.request.messages;
    const context=items.find(m=>m.parts.some(z=>z.payload.Context));
    const ordinary=items.filter(m=>m!==context);
    assert.deepEqual(copy(ordinary),copy(expected));
    if(width){
      assert(context);
      const anchor=ordinary.find(x=>x.role==='User');
      assert.equal(items.indexOf(context),ordinary.indexOf(anchor));
      const key=anchor.id+'/opencode-context';
      assert.equal(context.id,contextId(key));
      if(anchor.id==='user2')assert.equal(context.id,'3677f8fc-807d-5553-baf4-f227e5666708');
      assert.equal(context.metadata,null);
      assert.equal(context.name,anchor.name);assert.equal(context.phase,anchor.phase);
      assert.equal(context.parts.length,directContext.chunks.length);
      for (let i=0;i<context.parts.length;i++){
       const part=context.parts[i];
       assert.equal(part.part_id,contextId(key+i));
       assert.equal(part.scope,'request');assert.equal(part.provenance,'context_builder');
       assert.deepEqual(part.payload.Context.chunk,directContext.chunks[i]);
      }
      keys.push(key);refs.add(context.parts);headers.add(context);arrays.add(items);
      assert.notEqual(context,lastEnvelope);lastEnvelope=context;lastId=context.id;
      if(!broker){
        context.parts[0].payload.Context.chunk={content:"detached sampled override"};
        context.name='changed generated envelope';
        directContext.chunks=contextChunks(width+(index%2),'update'+index);
      }
    }else assert.equal(context,undefined);
    if(stop==='abort'&&index===1)signal.abort(Error('cancel after start'));
    return {stream_id:'fixture'};
  }
  if(broker)p=copy(p);
  if(method==='host.context.build')return broker?copy(directContext):directContext;
  if(method==='host.events.emit')return {};
  if(method==='host.tools.select')return {output:{tools:[]}};
  if(method==='host.context.prepare'){
   const {input}=p;
   assert.deepEqual(input.messages,input.request.messages);
   assert(!input.messages.some(m=>m.parts.some(part=>part.scope==='request')));
   const overflow=input.reason==='context_window_exceeded';
   prepared++;
   const change=overflow?stop!=='overflow-skip':stop==='rebase'&&index===1;
   let rows=input.messages;
   if(change)rows=[row('new-anchor','User','rebase')];
   changing=change;
   expected=copy(rows);
   return {output:{changed:change,messages:copy(rows),user_message_replacements:[]},target:change?{revision:7}:null};
  }
  if(method==='host.history.checkpoint'){
    const h=p.history;checkpoints++;
    assert(![...(h.history_replacement??[]),...h.new_messages].some(m=>m.parts.some(part=>part.scope==='request')));
    const durable=policy!=='none';
    if(!durable){ changing=false; return {revision:null,history:copy(h),messages:copy([...(h.history_replacement??[]),...h.new_messages])};}
    let messages=copy([...(h.history_replacement??raw),...h.new_messages]);
    if(!changing){
       const anchor=messages.find(m=>m.role==='User');
       if(anchor){
         if(policy==='switch'&&index%2)anchor.id='changed-'+index;
         if(policy==='switch'||policy==='refresh'){
           anchor.name='from-ack-'+index;anchor.phase='p-'+index;anchor.metadata={ack:index};
           if(index%2)messages.unshift(row('notice-'+index,'Developer'));
         }
       }
    }
    changing=false;expected=copy(messages);
    return {revision:policy==='zero'?0:checkpoints,history:copy(h),messages};
  }
  if(method==='host.model.stream.next'){
    ++index;
    if((stop.startsWith('overflow')&&index===1)||(stop==='overflow-twice'&&index===2))
      return {type:'error',failure:{kind:'context_window_exceeded',message:'overflow',completed_messages:[]}};
    if(stop==='failure'&&index===2)return {type:'error',failure:{kind:'other',message:'stop',completed_messages:[]}};
    measured=24;
    return {type:'response',response:{messages:[row('m'+index,'Assistant')],tool_calls:[],finish_reason:'Stop',usage:{input_tokens:22,output_tokens:2}}};
  }
  throw Error('unexpected invocation '+method);
 }};
 const output=broker?await mod.createBrokerWorkflowExport(binding).invoke('run',req,ctx):await mod.workflow(req,ctx);
 assert.deepEqual(history,raw);
 const shouldFail=(stop==='absent'&&width>0)||(stop==='abort'&&steps>1)||(stop==='failure'&&steps>1)||
    stop==='overflow-twice'||stop==='overflow-skip'||(stop==='overflow'&&policy==='none');
 if(shouldFail)assert.equal(output.status,'error',JSON.stringify(output));
 else assert.equal(output.status,'success',JSON.stringify(output));
 assert.equal(headers.size,keys.length);assert.equal(arrays.size,keys.length);
 const distinct=keys.filter((key,i)=>i===0||key!==keys[i-1]).length;
 assert.equal(refs.size,keys.length);
 assert.equal(seen.length,budget.length);
 return {budget,wire:JSON.stringify({trace,output,events:synthetic.ocEvents}),vectors:refs.size,requestKeys:keys.length,counts:{index,prepared,checkpoints}};
}
const digest=createHash('sha256');
let proof=0,outcomeErrors=0,different=0,total=0,paid=0;
const sample={};
for (const broker of [false,true]) for(const policy of ['none','zero','durable','switch','refresh'])
 for(const width of [0,1,5]) for(const steps of [1,2,6])
 for(const stop of ['normal','absent','abort','failure','rebase','overflow','overflow-skip','overflow-twice']){
  const config={broker,policy,width,steps,stop};
  const a=await run(before,config),b=await run(after,config);
  assert.equal(a.wire,b.wire);
  assert.equal(a.budget.length,b.budget.length);
  for(let i=0;i<a.budget.length;i++){
   const x=a.budget[i],y=b.budget[i];total++;
   const extra=(broker&&width>0&&stop!=='absent')?1:0;paid+=extra;
   assert.equal(y.rows,x.rows+extra);
   assert.ok(y.amount>=x.amount);
   if(y.amount!==x.amount)different++;
   else if(!extra)assert.deepEqual(y,x);
  }
  proof++;
  if(JSON.parse(b.wire).output.status==='error')outcomeErrors++;
  digest.update(b.wire);
  if(broker&&width===1&&steps===6&&stop==='normal')sample[policy]=[a.budget[0].amount,b.budget[0].amount];
 }
console.log(JSON.stringify({proof,outcomeErrors,total,different,paid,digest:digest.digest('hex'),sample}));
