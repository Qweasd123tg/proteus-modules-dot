import assert from 'node:assert/strict';
import { Socket } from 'node:net';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import {createHash} from 'node:crypto';

const [left,right]=process.argv.slice(2);
globalThis.fetch=Socket.prototype.connect=()=>{throw Error('unexpected network');};
const load=tag=>import(pathToFileURL(resolve(tag,'workflow/opencode-runtime/workflow.mjs')).href);
const [before,after]=await Promise.all([load(left),load(right)]);
const id=/\b[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/g;
const encode=object=>JSON.stringify(object).replace(id,'<ephemeral>');
const hash=createHash('sha256');
let checks=0;
const binding={slot:"workflow",module_id:"opencode_loop",contract_version:"v1",composition:"select_one",module_config:{}};
const oldArchive=left.includes("installed/base/");
const text=value=>({Text:{text:value}});
const reasoning=value=>({ReasoningSummary:{text:value}});
const part=(identifier,payload)=>({part_id:"p"+identifier,provenance:'model',scope:'conversation',payload});
const row=(identifier,role,parts)=>({id:identifier,role,parts,name:null,phase:null,tool_call_id:null,metadata:null});
async function run(api,provider,length,mode,kind){
    const ctrl=new AbortController();
    const history=[row('user','User',[part('q',text('user text'))])];
    const runtime={model_ref:{provider,model:'deepseek-v4.1-flash'},instructions:[],reasoning:{effort:'high'},max_input_tokens:128000};
    const fragments=[part('prefix',text('prefix'))];
    for(let j=0;j<length;j++) fragments.push(part('long-'+j,j%3===0?reasoning('private reasoning'):
        text(j%7===0?'':'fragment-'+j)));
    const reply={messages:[row('answer','Assistant',fragments),row('tail','Assistant',[part('tail',text('last'))])],
        tool_calls:[],finish_reason:'Stop',usage:{input_tokens:17,output_tokens:5}};
    const trace=[];
    let checkpoint=0;
    const factory=kind==='broker'?api.createBrokerWorkflowExport:api.createWorkflowExport;
    // Any extra JS arguments are ignored; only the broker factory owns its private symbol.
    assert.equal(factory.length,1);
    const { manifest, invoke } = factory(binding,Symbol('JSON_BROKER'),true);
    assert.equal(manifest.module_id,"opencode_loop");
    const originalText=reply.messages.flatMap(m=>m.parts.filter(p=>p.payload.Text).map(p=>p.payload.Text.text)).join('\n');
    const output=await invoke("run",{task:{cwd:'/fixture',text:'question'},history,runtime},{
        signal:ctrl.signal,
        async hostCall(method,p){
            trace.push([method,structuredClone(p)]);
            if(method==='host.events.emit')return {};
            if(method==='host.context.build')return {chunks:[],token_estimate:null};
            if(method==='host.tools.select')return {output:{tools:[]},candidates:[]};
            if(method==='host.context.prepare') {
                assert.equal(p.input.messages===history,kind==='broker');
                return {output:{messages:p.input.messages,changed:false},target:null};
            }
            if(method==='host.model.stream.start'){
                if(mode==='cancel-start')ctrl.abort(Error('fixture canceled'));
                return {stream_id:'fixture-stream'};
            }
            if(method==='host.model.stream.next')return {type:'response',response:reply};
            if(method==='host.history.checkpoint'){
                assert.equal(p.history.new_messages[0],reply.messages[0]);
                checkpoint++;
                if(mode==='edit-object')reply.messages[0].parts[0].payload.Text.text='updated via original object';
                if(mode==='replace-lists')reply.messages[0].parts=[part('replaced',text('after checkpoint'))];
                if(mode==='drop-text')reply.messages.forEach(m=>m.parts=m.parts.filter(p=>!p.payload.Text));
                if(mode==='ack-other')return {revision:3,messages:history,
                    history:{new_messages:[row('durable','Assistant',[part('ack',text('durable ack only'))])],history_replacement:null,compactions:[]}};
                if(mode==='reject-checkpoint')throw Error('fixture checkpoint refused');
                return {revision:null};
            }
            throw Error(method);
        },
    });
    assert.equal(checkpoint,mode==='cancel-start'?0:1);
    if(mode==='cancel-start'||mode==='reject-checkpoint'){
        assert.equal(output.status,'error');
        assert.ok(!trace.some(([method,p])=>method==='host.events.emit'&&p.event.TurnFinished));
    }else{
        const late=kind==='direct'||oldArchive;
        const expected=late?reply.messages.flatMap(m=>m.parts.filter(p=>p.payload.Text).map(p=>p.payload.Text.text)).join('\n'):originalText;
        assert.equal(output.status,'success',JSON.stringify(output.failure));
        assert.equal(output.result.output.text,expected);
        if(late&&mode==='edit-object')assert.ok(expected.startsWith('updated via original object'));
        if(late&&mode==='replace-lists')assert.equal(expected,'after checkpoint\nlast');
        if(late&&mode==='drop-text')assert.equal(expected,'');
        if(mode==='ack-other'){
            assert.equal(output.result.new_messages[0].id,'durable');
            assert.notEqual(expected,'durable ack only');
        }
    }
    return {manifest,output,trace};
}
for(const provider of ['opencode-go','opencode'])for(const length of [0,3,17,127])
  for(const mode of ['ordinary','edit-object','replace-lists','drop-text','ack-other','reject-checkpoint','cancel-start'])
  for(const kind of ['direct','broker']) {
    const a=await run(before,provider,length,mode,kind),b=await run(after,provider,length,mode,kind);
    assert.equal(encode(a),encode(b),[provider,length,mode,kind]);
    hash.update(mode+':'+kind+':'+encode(a)+'\n');checks++;
  }
function failure(action){
    try { action();throw Error("unexpected success"); }
    catch(error) { return {type:error.name,message:error.message}; }
}
let refused=0;
for(const key of ['createWorkflowExport','createBrokerWorkflowExport']){
    const invalid=[undefined,{},...Object.entries({slot:'model',module_id:'other',contract_version:'v2',
     composition:'ordered_many',module_config:{unknown:true}}).map(([k,v])=>({...binding,[k]:v}))];
    for(const b of invalid) {
       const original=failure(()=>before[key](b));
       const candidate=failure(()=>after[key](b));
       assert.notEqual(original.message,"unexpected success");
       assert.deepStrictEqual(original,candidate);
       hash.update(JSON.stringify(candidate));refused++;
    }
    const a=failure(()=>before[key](binding).invoke("other",{})),b=failure(()=>after[key](binding).invoke("other",{}));
    assert.equal(b.message,"Unsupported workflow method other");
    assert.deepStrictEqual(a,b);refused++;
}
console.log(left,right,checks,refused,hash.digest('hex'));
