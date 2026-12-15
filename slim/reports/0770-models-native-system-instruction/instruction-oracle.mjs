import assert from 'node:assert/strict';
import { Socket } from 'node:net';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
const [left,right]=process.argv.slice(2);
globalThis.fetch=Socket.prototype.connect=()=>{throw Error('unexpected network');};
const read=(tag,path)=>import(pathToFileURL(resolve(tag,path)).href);
async function side(tag){
    const {createPromptExport}=await read(tag,'workflow/opencode-runtime/prompt.mjs');
    const {createCompactionExport}=await read(tag,'workflow/opencode-runtime/compaction.mjs');
    const {workflow}=await read(tag,'workflow/pi-runtime/loop.mjs');
    const {preparation}=await read(tag,'workflow/pi-runtime/compaction.mjs');
    return {createPromptExport,createCompactionExport,workflow,preparation};
}
const [before,after]=await Promise.all([side(left),side(right)]);
const hash=createHash('sha256');
let checks=0;
const signal=()=>new AbortController().signal;
const uuid=/\b[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/g;
async function get(f){
    try {return {success:await f()};} catch(e) {return {name:e.name,message:e.message,code:e.code};}
}
async function compare(label,f){
    const digest=value=>JSON.stringify(value).replace(uuid,'<generated>');
    const a=await get(()=>f(before)),b=await get(()=>f(after));
    assert.equal(digest(a),digest(b),label);
    assert.ok(b.success,b.message??label);
    hash.update(label+':'+digest(a)+'\n');checks++;
    return b.success;
}
const binding=module_id=>({slot:'hook',module_id,contract_version:'v1',composition:'ordered_many',module_config:{}});
const system=(text,priority)=>({kind:'System',text,priority});
const row=(i,role,text)=>({id:'m'+i,role,phase:null,name:null,tool_call_id:null,metadata:null,
    parts:[{part_id:'p'+i,provenance:role==='User'?'user':'model',scope:'conversation',payload:{Text:{text}}}]});
const reply=(text)=>({messages:[row('answer','Assistant',text)],tool_calls:[],finish_reason:'Stop',usage:{input_tokens:35,output_tokens:8}});
const assertInstruction=(instruction,legacyOrder=false)=>{
    assert.deepEqual(Object.keys(instruction),legacyOrder?['kind','priority','text']:['kind','text','priority']);
    assert.equal(instruction.kind,'System');
    assert.equal(instruction.priority,100);
    assert.equal(typeof instruction.text,'string');
};
const choices=[
    [],
    [system('small',17)],
    [system('important',211),system('tiny',-4),system('fixed',100)],
    [{kind:'System',priority:0,text:'raw order preserved'},system('duplicate',100),system('duplicate',100)],
];
const overrides=[undefined,'custom prompt','\u00a0Живой текст\nλ',''];
const note=(text)=>({source:'fixture',render_mode:'verbatim',content:text,path:null,score:null,metadata:{"pi/prompt":"system"}});
for(const provider of ['opencode-go','opencode'])for(const prior of choices)for(const custom of overrides){
    const out=await compare('OpenCode prompt envelope',async s=>{
        const exportBinding=binding('opencode_prompt');
        if(custom!==undefined) exportBinding.module_config.agent_system=custom;
        const request={model:{provider,model:'deepseek-v4.1-flash'},tools:[{name:'read'}],
            messages:[row(1,'User','fixture')],instructions:prior};
        const source=JSON.stringify(request);
        const out=(await s.createPromptExport(exportBinding).invoke('hook.invoke',{event:{event:'before_model',request}},{signal:signal()})).result;
        assert.equal(JSON.stringify(request),source);
        assert.equal(out.action,'model_context');
        assert.deepEqual(out.instructions.slice(0,-1),prior);
        assertInstruction(out.instructions.at(-1));
        return out;
    });
    assert.equal(out.instructions.length,prior.length+1);
}
for(const provider of ['openai-codex','opencode-go'])for(const prior of choices)for(const custom of ['λ prompt','   ',null]){
    const out=await compare('Pi workflow envelope',async s=>{
        const history=[row(1,'User','fixture')];
        const task={cwd:'/fixture',text:'question'};
        const runtime={model_ref:{provider,model:'gpt-5.6-luna'},reasoning:{effort:'high'},instructions:prior};
        let originalCalls=0;
        const frames=[];
        const result=await s.workflow({task,history,runtime},{signal:signal(),catalogProvider:provider,async hostCall(m,p){
            if(m==='host.events.emit')return {};
            if(m==='host.context.build')return {chunks:custom===null?[]:[note(custom)],token_estimate:null};
            if(m==='host.tools.select')return {output:{tools:[]},candidates:[]};
            if(m==='host.context.prepare')return {output:{messages:p.input.messages,changed:false},target:null};
            if(m==='host.model.stream.start'){
                const actual=p.request.instructions;
                assert.deepEqual(actual.slice(0,-1),prior);
                assertInstruction(actual.at(-1));frames.push(actual);
                if(custom?.trim())assert.ok(actual.at(-1).text.startsWith(custom));
                originalCalls++;
                return {stream_id:'fixture'};
            }
            if(m==='host.model.stream.next')return {type:'response',response:reply('done')};
            if(m==='host.history.checkpoint')return {revision:null};
            throw Error(m);
        }});
        assert.equal(result.status,'success',JSON.stringify(result));
        assert.equal(originalCalls,1);
        return frames[0];
    });
    assert.equal(out.length,prior.length+1);
}
const largeHistory=Array.from({length:16},(_,i)=>row(i,i%2?'Assistant':'User',('Synthetic history '+i+'\n').repeat(2400)));
largeHistory.push(row('last','User','latest safe input'));
for(const provider of ['openai-codex','opencode-go'])for(const reason of [undefined,'manual']){
    const out=await compare('Pi compact envelope preserves historical key order',async s=>{
        const seen=[];
        const request={model:{provider,model:'gpt-5.6-luna'},reasoning:{effort:'high'}};
        const packet={event:{event:'before_context',input:{request,token_estimate:1600000,reason},
             output:{messages:largeHistory,user_message_replacements:[]}}};
        const outcome=await s.preparation(packet,{signal:signal(),catalogProvider:provider,async hostCall(method,p){
            assert.equal(method,'host.model.complete');
            assert.ok(p.request.instructions.length);
            for(const instruction of p.request.instructions) assertInstruction(instruction,true);
            assert.deepEqual(p.request.tools,[]);
            seen.push(p.request.instructions);
            return reply('Previous tasks remained local.');
        }});
        assert.equal(outcome.result.action,'context_preparation');
        return seen;
    });
    assert.ok(out.length);
}
const summary='## Objective\n- Retain the fixture.\n\n## Work State\n### Completed\n- Read it.\n\n## Next Move\n1. Continue.';
for(const provider of ['opencode-go','opencode'])for(const reason of [undefined,'manual','overflow']) {
    const out=await compare('OpenCode complete callback canonical rank',async s=>{
        const request={model:{provider,model:'deepseek-v4.1-flash'},tools:[],reasoning:{effort:'high'},
            instructions:[system('Prior lower rank fixture',12)],limits:{max_input_tokens:200000,max_output_tokens:512}};
        const history=[row('first','User','safe original input'),row('second','Assistant','worked'),row('last','User','current item')];
        const packet={event:{event:'before_context',target:{revision:1},
            input:{request,messages:history,reason,token_estimate:180000,window_tokens:200000},
            output:{messages:history,changed:false,token_estimate:180000,user_message_replacements:[]}}};
        const frames=[];
        const answer=await s.createCompactionExport(binding('opencode_compact')).invoke('hook.invoke',packet,{signal:signal(),async hostCall(m,p){
            assert.equal(m,'host.model.complete');
            assert.ok(p.request.instructions.length);
            p.request.instructions.forEach(x=>assertInstruction(x));
            assert.deepEqual(p.request.tools,[]);
            frames.push(p.request.instructions);
            return reply(summary);
        }});
        assert.equal(answer.result.action,'context_preparation');
        return frames;
    });
    assert.ok(out.length);
}
console.log(left,right,checks,hash.digest('hex'));
