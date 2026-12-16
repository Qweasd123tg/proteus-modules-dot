import assert from 'node:assert/strict';
import * as old from './before/workflow/opencode-runtime/workflow.mjs';
import * as revised from './after/workflow/opencode-runtime/workflow.mjs';
globalThis.fetch=()=>{throw Error('offline')};
const binding={slot:'workflow',module_id:'opencode_loop',contract_version:'v1',composition:'select_one',module_config:{}};
const user={id:'u',role:'User',parts:[{payload:{Text:{text:'Q'}}}]};
async function check(mod,broker,contextMode,historyMode,stage){
 const log=[],abort=new AbortController();let reads=0,length=0;
 const row=structuredClone(user);
 const chunk={content:'project notes',source:'opencode:instructions',render_mode:'verbatim'};
 const context={chunks:[chunk],token_estimate:null};
 switch(contextMode){
 case 'throw':
 case 'aborting':
 case 'mutating':
 case 'missing':
   Object.defineProperty(context,'chunks',{get(){
     log.push('get-chunks-'+(++reads));
     if(reads===2){
       if(contextMode==='throw')throw Error('direct chunks getter');
       if(contextMode==='aborting')abort.abort(Error('direct getter cancelled'));
       if(contextMode==='missing')return undefined;
       if(contextMode==='mutating')return [{content:'second'}];
     }
     return [chunk];
   }});break;
 case 'length':
   context.chunks={get length(){log.push('length-'+(++length));if(length===2)throw Error('direct length');return 1;}};
   break;
 case 'map':
   context.chunks={length:1,get map(){log.push('map');throw Error('direct map');}};break;
 case 'content':
   Object.defineProperty(chunk,'content',{enumerable:true,get(){log.push('content');throw Error('direct content');}});break;
 case 'string':context.chunks='not chunks';break;
 case 'arraylike':context.chunks={length:1};break;
 case 'null':context.chunks=null;break;
 case 'nullrow':context.chunks=[null];break;
 case 'undefrow':context.chunks=[{}];break;
 case 'nullcontent':context.chunks=[{content:null}];break;
 case 'numeric':context.chunks=[{content:1}];break;
 case 'invalid-object':context.chunks=[{content:{}}];break;
 case 'none':context.chunks=[];break;
 }
 let history=[row];
 if(historyMode==='bad-id')row.id={toString:null};
 if(historyMode==='unknown')row.parts=[{payload:{Other:{}}}];
 if(historyMode==='bad-media')row.parts=[{payload:{Image:{image:{}}}}];
 if(historyMode==='no-user')row.role='System';
 if(historyMode==='null')history=[null];
 if(historyMode==='missing-parts')delete row.parts;
 if(historyMode==='role-getter') Object.defineProperty(row,'role',{get(){log.push('role');throw Error('direct role');}});
 const req={history,task:{cwd:'/fixture',text:'no-op'},runtime:{model_ref:{provider:'fixture',model:'model'},execution_id:'x',
   instructions:[],max_input_tokens:50000,reasoning:{effort:'high'}}};
 const invocation={signal:abort.signal,async hostCall(method,p){
   log.push(method);
   if(method==='host.events.emit')return {};
   if(method==='host.context.build')return broker?structuredClone(context):context;
   if(method==='host.tools.select'){
     if(stage==='before')abort.abort(Error('cancel before native'));
     return {output:{tools:[]}};
   }
   if(method==='host.context.prepare'){
     log.push(p.input.token_estimate);
     if(stage==='throw')throw Error('prepare refused');
     if(stage==='during')abort.abort(Error('cancel during prepare'));
     if(stage==='rebase')return {output:{changed:true,messages:[structuredClone(user)],user_message_replacements:[]},target:{revision:3}};
     return {output:{changed:false,messages:p.input.messages}};
   }
   if(method==='host.history.checkpoint')return {revision:4,messages:[structuredClone(user)],history:p.history};
   if(method==='host.model.stream.start')log.push(JSON.stringify(p));
   throw Error('stop:'+method);
 }};
 const output=broker?await mod.createBrokerWorkflowExport(binding).invoke('run',req,invocation):await mod.workflow(req,invocation);
 assert.equal(output.status,'error');return {output,log};
}
const passive=['string','arraylike','null','nullrow','undefrow','nullcontent','numeric','invalid-object','none'];
const tally={broker:0,direct:0};
for(const broker of [false,true])
 for(const cm of broker?[...passive,'valid']:[...passive,'valid','throw','aborting','mutating','missing','length','map','content'])
 for(const hm of ['valid','bad-id','unknown','bad-media','no-user','null','missing-parts',...(!broker?['role-getter']:[])])
 for(const stage of ['start','before','during','throw','rebase']){
   if(broker&&cm==='valid'&&hm==='valid')continue; // intended estimate difference for real contexts
   const expected=await check(old,broker,cm,hm,stage);
   const actual=await check(revised,broker,cm,hm,stage);
   assert.deepEqual(actual,expected,[broker,cm,hm,stage].join('/'));
   tally[broker?'broker':'direct']++;
 }
console.log(JSON.stringify(tally));
