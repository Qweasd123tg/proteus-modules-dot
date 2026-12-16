// Exact installed workflow factory + direct call, nativeContext before/after (without SDK).
import assert from 'node:assert/strict';
import {contextId} from './before/workflow/opencode-runtime/projection-id.mjs';
import * as base from './before/workflow/opencode-runtime/workflow.mjs';
import * as next from './after/workflow/opencode-runtime/workflow.mjs';
import {nativeContext} from './before/workflow/opencode-runtime/context-projection.mjs';
import {nativeContext as changedContext} from './after/workflow/opencode-runtime/context-projection.mjs';
import {estimateContext} from './before/workflow/opencode-runtime/node_modules/@opencode/core/entry3.mjs';
globalThis.fetch=()=>{throw Error("offline")};
const copy=structuredClone;
const binding={slot:"workflow",module_id:"opencode_loop",contract_version:"v1",composition:"select_one",module_config:{}};
const message=(id,role,text=id,metadata=null)=>({id,role,phase:null,name:null,tool_call_id:null,metadata,
    parts:[{part_id:'pid-'+id,scope:'conversation',provenance:'fixture',payload:{Text:{text}}}]});
const chunk=content=>({source:"opencode:instructions",content,render_mode:'verbatim',path:null,score:null});
const user=message('u','User','next question'), lead=message('d','Developer','host only');
const assistant=message('a','Assistant','response',{opencode_tokens:{input:340,output:14,cache:{read:50,write:3},reasoning:7}});
const cp=message("summary","User","<conversation-checkpoint>summary</conversation-checkpoint>",{opencode_compaction:
    {type:"compaction",status:"completed",summary:"earlier task",recent:[]}});
const other=copy(assistant);other.metadata.opencode_model={providerID:'different'};
const zero=copy(assistant);zero.metadata.opencode_tokens={input:0,output:900,cache:{read:0,write:0},reasoning:7};
const media=copy(user);media.parts.push({payload:{Image:{image:{data:"eA==",mime_type:'image/png'}}}});
const orphan=message("orphan","Tool","not a native-visible row");
const bad=copy(user);bad.parts.unshift({payload:{Image:{image:{}}}});
const anchorChange={...cp,id:"new-summary"};
const tool=message('tool-call','Assistant');tool.parts=[{payload:{ToolCall:{call:{name:'label',id:'id',args:{x:3}}}}}];
const result=message('tool-result','Tool');result.parts=[{payload:{ToolResult:{result:{ok:true,call_id:'id',output:'notes',content:[]}}}}];
const cases=[
 ['first',[lead,user]],['existing',[user,assistant,lead]],['trailing',[assistant,lead,user]],
 ['other',[user,other,lead]],['unmeasured',[user,zero,lead]],['terminal',[lead,cp]],
 ['checkpoint',[lead,cp,user]],['lastUsage',[lead,user]],['attachments',[media]],
 ['skippedPrior',[lead,orphan,user]],['toolTrail',[tool,result,user]],['sameRef',[user,user]],
 ['missing',[lead]],['acceptedMissing',[lead]],['accepted',[user]],['noUserAfter',[user]],
 ['failedAck',[user]],['aborted',[user]],['malformed',[lead,bad]],['mutable',[lead,user]],
 ['none',[lead,user]],['emptyText',[lead,user]],['silentReplacement',[lead,user]],['changeInAck',[user]],
 ['many',[...Array.from({length:6000},(_,i)=>message('n'+i,'Developer','n')),user]],
 ['threshold',[lead,user]],['refused',[lead,user]],['post-anchor',[user,assistant,user]],['cacheOnly',[user,{...assistant,metadata:{opencode_tokens:{input:0,output:2,reasoning:1,cache:{read:3,write:0}}}}]],['zeroMeasured',[lead,user]],
];
let checks=0,checkpointAttempts=0,errs=0,pairs=0,balanced=0,threshold=[];
async function trial(mod,broker,label,items){
 const history=copy(items);
 const runtime={model_ref:{provider:"opencode-go",model:"deepseek-v4.1-flash"},execution_id:'synthetic',
   instructions:[{text:'local instructions'}],max_input_tokens:50000,reasoning:{effort:"high"}};
 if(['lastUsage','zeroMeasured'].includes(label))runtime.model_context=[{kind:'usage',last_tokens:label==='lastUsage'?35000:0}];
 const req={history,task:{text:'task',cwd:'/demo'},runtime};
 const ctx={chunks:label==='none'?[]:label==='emptyText'?[chunk('')]:label==='threshold'?[chunk('x'.repeat(34000))]:
       [chunk("one-file"),chunk("two-file")],token_estimate:null};
 const beforeHistory=copy(history), controller=new AbortController();
 let input,sent,ack,projection,events=[],phases=[],auto;
 globalThis.__measure=[];
 const invocation={signal:controller.signal,async hostCall(method,p){
   phases.push(method);if(broker)p=copy(p);
   if(method==='host.events.emit'){events.push(copy(p));return {}}
   if(method==='host.context.build')return broker?copy(ctx):ctx;
   if(method==='host.tools.select')return {output:{tools:[]}};
   if(method==='host.context.prepare'){
     input=copy(p.input);projection=globalThis.__measure[0];globalThis.__measure=null;
     assert.deepEqual(input.messages,beforeHistory);assert.deepEqual(input.request.messages,beforeHistory);
     assert.equal(input.reason,'opencode_before_sampling');
     if (label==='refused')throw Error('host refused preparation');
     if (label==='aborted')controller.abort(Error('cancelled during prepare'));
     if (label==='mutable'){
        p.input.messages[1].id='user-after-reentry';
        ctx.chunks=[chunk('new file')];
     }
     const compact=await changedContext(input,input.messages);
     assert.deepEqual(compact,await nativeContext(input,input.messages));
     if(label==='terminal')assert.equal(compact.messages.at(-1).type,'compaction');
     else assert.equal(compact.messages.at(-1).tokens?.input,input.token_estimate);
     assert(!compact.messages.some(x=>x.text==='one-file\ntwo-file'));
     auto=label==='threshold'&&input.token_estimate>=34000;
     const changed=auto||['accepted','acceptedMissing','noUserAfter','failedAck','silentReplacement','changeInAck'].includes(label);
     return {output:{changed,messages:changed?(label==='noUserAfter'?[lead]:[cp]):input.messages,user_message_replacements:[]},
       target:changed?{revision:3}:null};
   }
   if(method==='host.history.checkpoint'){
     ack=copy(p);if(label==='failedAck')throw Error('ack refused');
     return {revision:label==='silentReplacement'?null:4,history:copy(p.history),
         messages:label==='changeInAck'?[anchorChange]:copy(p.history.history_replacement)};
   }
   if(method==='host.model.stream.start'){sent=copy(p.request);throw Error("stop before sampling")}
   throw Error('unexpected:'+method);
 }};
 const ret=broker?await mod.createBrokerWorkflowExport(binding).invoke('run',req,invocation):
       await mod.workflow(req,invocation);
 assert.equal(ret.status,'error');const message=ret.failure.message;
 if(label==='malformed'){
  assert.match(message,/non-inline/);assert(!input);assert(!sent);
  globalThis.__measure=null;return {phases,events,ret};
 }
 assert.ok(input&&projection);
 if(['existing','post-anchor','cacheOnly'].includes(label))assert.ok(projection.i>=0);
 if(['first','other','zeroMeasured','unmeasured'].includes(label))assert.equal(projection.i,-1);
 if(label==='terminal')assert.equal(projection.m.at(-1).type,'compaction');
 const expectedError={
   missing:"OpenCode conversation has no user message",noUserAfter:"OpenCode conversation has no user message",
   failedAck:'ack refused',aborted:'cancelled during prepare',refused:'host refused preparation'
 }[label];
 assert.equal(message,expectedError??'stop before sampling',label);if(expectedError)errs++;
 if(ack){
   assert(!JSON.stringify(ack).includes('opencode:instructions'));checkpointAttempts++;
 }
 if(sent){
   assert.deepEqual(sent.messages.filter(x=>!x.parts.some(p=>p.payload.Context)).map(x=>x.id), 
    (ack?(label==='changeInAck'?[anchorChange]:[cp]):history).map(x=>x.id));
   const c=sent.messages.find(x=>x.parts.some(p=>p.payload.Context));
   const u=sent.messages.find(x=>x!==c&&x.role==='User');
   if(label==='none')assert.equal(c,undefined);
   else{
     assert.equal(c.id,contextId(u.id+'/opencode-context'));
     assert.deepEqual(c.parts.map(x=>x.payload.Context.chunk),ctx.chunks);
     assert.equal(c.metadata,null);
   }
   if(!ack&&label!=='mutable'){
     const baseline=await nativeContext({...input,token_estimate:null},sent.messages);
     // Standalone unmodified native projection of exactly what the model sees.
     const target=Math.max(estimateContext(baseline),runtime.model_context?.[0].last_tokens??0);
     if(mod===next&&broker){
       assert.deepEqual(projection.m,baseline.messages);
       assert.equal(input.token_estimate,target);
       balanced++;
     }
   }
 }
 if(label==='threshold')threshold.push({broker,new:mod===next,n:input.token_estimate,auto,ack:!!ack});
 checks++;
 return {phases,events,ret,ack,sent,n:input.token_estimate};
}
for(const broker of [false,true])for (const [label,history] of cases){
 if(broker&&label==='mutable')continue;
 const {n:x,...a}=await trial(base,broker,label,history),{n:y,...b}=await trial(next,broker,label,history);
 if(label!=='threshold')assert.deepEqual(a,b,label);
 if(['existing','lastUsage','post-anchor','cacheOnly','none','emptyText','missing','acceptedMissing'].includes(label))assert.equal(x,y,label);
 if(!broker)assert.equal(x,y,label);
 if(broker&&['first','zeroMeasured','other','unmeasured','threshold','trailing','toolTrail'].includes(label))assert.ok(y>x,label);
 pairs++;
}
assert.deepEqual(threshold.map(x=>x.auto),[false,false,false,true]);
console.log(JSON.stringify({pairs,checks,checkpointAttempts,errs,balanced,threshold}));
