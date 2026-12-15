// Exercise the installed Pi/OpenCode model projections and compact prompt.
// Only compaction's pure projection is exposed in memory; no tool is executed.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {registerHooks} from 'node:module';
import {Socket} from 'node:net';
import {realpathSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
assert.equal(process.argv.length,3);
const prefix=realpathSync(process.argv[2]);
const folder=s=>pathToFileURL(prefix+'/share/'+s+'-runtime/').href;
const oc=folder('opencode'),pi=folder('pi');
let network=0;
globalThis.fetch=Socket.prototype.connect=()=>{network++;throw Error('unexpected network');};
let exposed=0;
registerHooks({load(url,ctx,next){
    const r=next(url,ctx);
    if(url===oc+'workflow/opencode-runtime/compaction.mjs'){
        const source=String(r.source);
        assert.equal(source.split('function canonicalPrompt(').length,2);
        exposed++;
        return {...r,source:source+'\nexport { canonicalPrompt };\n'};
    }
    return r;
}});
const [
    {NativeResponseCollector}, {canonicalAnswer}, {canonicalPrompt},
    {toNativeRequest},{LanguageModel},
]=await Promise.all([
    import(oc+'model/opencode-provider/response.mjs'),import(pi+'model/pi-provider/response.mjs'),
    import(oc+'workflow/opencode-runtime/compaction.mjs'),import(oc+'model/opencode-provider/messages.mjs'),
    import(oc+'workflow/opencode-runtime/node_modules/@opencode/ai/dist/index.js'),
]);
assert.equal(exposed,1);
const hash=createHash('sha256');
const notes={pi:0,provider:0,compaction:0,roundtrip:0,blocked:0,signed:0};
const mark=(key,row)=>{
    hash.update(JSON.stringify([key,row])+'\n');notes[key]++;
};
const fields=['id','name','args','surface','raw_arguments'];
const mimic={surface:'workflow_function',raw_arguments:'["not_the_decoded_arguments"]'};
const ids=['x','tool 1','шаг-😀','id/tool:part','0001','__proto__','constructor','A'.repeat(33)];
const names=['read','lookup case','native/α','tool-0','toString','constructor','split line\nname','X'];
const simpleArgs=[
    null,false,true,0,-0,4.5,'','é\n\0🙂',[],[3,{nested:[false,null]}],{value:'string'},
    {'a/b': [1,2]},Object.create(null),Object.assign(Object.create(null),{value:0}),JSON.parse('{"__proto__":{"x":2}}'),
];
const request={operation:'Complete',response_format:'Text',tool_choice:'None',
    tools:[],instructions:[],limits:{},sampling:{},cache:{},client_metadata:{}};
const model=LanguageModel.make({id:'local',provider:'local',route:{}});
function callFields(call, id,name,args,kind) {
    assert.deepEqual(Object.keys(call),fields);
    assert.deepEqual(call,{id,name,args,surface:'function',raw_arguments:null});
    assert.equal(call.args,args); // the envelope shares the already parsed arguments, not a clone
    mark(kind,call);
}
for(let i=0;i<ids.length;i++)for(let j=0;j<names.length;j++)for(let k=0;k<simpleArgs.length;k++){
    const id=ids[i], name=names[j], args=simpleArgs[k];
    const payload={type:'toolCall',id,name,arguments:args,...mimic,nativeKey:'fixture-meta'};
    const nativeMsg={role:'assistant',stopReason:'toolUse',provider:'fixture',api:'fixture',model:'fixture',
        content:[payload], usage:{input:2,output:1,cacheRead:5,cacheWrite:7},responseId:'fixture',endTurn:false};
    const piResult=canonicalAnswer(nativeMsg,'assistant-pi');
    const piCall=piResult.tool_calls[0];
    callFields(piCall,id,name,args,'pi');
    assert.equal(piCall,piResult.messages[0].parts[0].payload.ToolCall.call);
    assert.deepEqual(piResult.messages[0].metadata.pi_native.parts[0],{...mimic,nativeKey:'fixture-meta'});
    assert.equal(piResult.finish_reason,'ToolCalls');
    assert.equal(piResult.end_turn,false);
    const collector=new NativeResponseCollector('assistant-oc');
    let opened=collector.push({type:'tool-input-start',id,name});
    assert.deepEqual(opened,[{ToolCallDelta:{call_id:id,name,args_delta:''}}]);
    const completed=collector.push({type:'tool-call',id,name,input:args,...mimic,namespace:'fixture-namespace',providerExecuted:false});
    collector.push({type:'finish',reason:{normalized:'tool-calls'}});
    const ocResult=collector.finish();
    const ocCall=ocResult.tool_calls[0];
    callFields(ocCall,id,name,args,'provider');
    assert.equal(ocCall,ocResult.messages[0].parts[0].payload.ToolCall.call);
    assert.equal(ocCall,completed[0].ToolCallFinished.call);
    assert.equal(ocResult.finish_reason,'ToolCalls');
    assert.equal(ocResult.end_turn,false);
    assert.deepEqual(ocResult.messages[0].metadata.opencode_native.parts[0],{type:'tool-call',namespace:'fixture-namespace',providerExecuted:false});
    const ctx=canonicalPrompt({role:'assistant',content:[{type:'tool-call',id,name,input:args,...mimic}]});
    assert.equal(ctx.role,'Assistant');
    const ctxCall=ctx.parts[0].payload.ToolCall.call;
    callFields(ctxCall,id,name,args,'compaction');
    assert.notEqual(ctxCall,ocCall);
    assert.notEqual(ctxCall,piCall);
    assert.notEqual(piCall,ocCall);
    // For ordinary JSON objects keep the call model-visible again, without a raw alternate.
    if(k>=10){
        const native=(await toNativeRequest({...request,messages:ocResult.messages},model)).messages[0].content[0];
        assert.deepEqual([native.id,native.name,native.input],[id,name,args]);
        assert.equal(Object.hasOwn(native,'raw_arguments'),false);
        mark('roundtrip',native);
    }
}
const circular={};circular.loop=circular;
for(const error of [
    [undefined,'Native tool input is not JSON'],[NaN,'Native tool input is not JSON'],[Infinity,'Native tool input is not JSON'],
    [Symbol('fixture'),'Native tool input is not JSON'],[()=>5,'Native tool input is not JSON'],[circular,'Native tool input is not JSON'],
    [Object.create({base:true}),'Native tool input is not JSON'],[new Date(0),'Native tool input is not JSON'],
]){
    for(const phase of ['direct','started']){
        const c=new NativeResponseCollector('invalid');
        if(phase==='started')c.push({type:'tool-input-start',id:'tool-fixture',name:'read'});
        let failure;
        assert.throws(()=>c.push({type:'tool-call',id:'tool-fixture',name:'read',input:error[0]}),e=>{
            assert.equal(e.code,'OPENCODE_MALFORMED_OUTPUT');assert.equal(e.message,error[1]);failure=e;return true;
        });
        assert.throws(()=>c.finish(),e=>e===failure);
        mark('blocked',failure.message);
    }
}
for(const type of ['tool-input-start','tool-input-delta','tool-input-end','tool-call'])for(const providerExecuted of [true,1,[],{},'present']){
    const c=new NativeResponseCollector('refused');
    assert.throws(()=>c.push({type,providerExecuted,id:'tool-fixture',name:'read',input:{}}),
        e=>e.code==='OPENCODE_MALFORMED_OUTPUT'&&e.message==='Provider-executed tools are unsupported by this model slot');
    mark('blocked',type);
}
for(const id of ['',undefined,null])for(const name of ['',undefined,null,'read']){
    const c=new NativeResponseCollector('refused');
    assert.throws(()=>c.push({type:'tool-call',id,name,input:{}}),e=>e.message==='Native content block lacks an id');
    mark('blocked','missing-id');
}
for(const name of ['',null,undefined,'changed']){
    const c=new NativeResponseCollector('refused');
    c.push({type:'tool-input-start',id:'call',name:'read'});
    assert.throws(()=>c.push({type:'tool-call',id:'call',name,input:{}}),e=>e.message==='Native tool name changed or is missing');
    mark('blocked','missing-or-changed-name');
}
for(const text of ['',' text','a\n💧'])for(const signature of ['', 'opaque+/=', null]){
    const native={content:[{type:'thinking',thinking:text,thinkingSignature:signature}],usage:{input:1,output:2,cacheRead:0,cacheWrite:0},stopReason:'stop'};
    const reply=canonicalAnswer(native,'pi-history');
    assert.deepEqual(reply.messages[0].parts[0].payload,{Reasoning:{text,signature}});
    mark('signed',reply.messages[0].parts[0].payload);
}
assert.equal(network,0);
assert.deepEqual(notes,{pi:960,provider:960,compaction:960,roundtrip:320,blocked:52,signed:9});
console.log(JSON.stringify({counts:notes,sha256:hash.digest('hex')}));
