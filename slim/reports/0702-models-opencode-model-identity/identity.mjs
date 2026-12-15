// Installed adapters, local SDK; observation points exist only in memory in this test.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {registerHooks} from 'node:module';
import {Socket} from 'node:net';
import {realpathSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
assert.equal(process.argv.length,3);
const root=pathToFileURL(realpathSync(process.argv[2]+'/share/opencode-runtime/workflow/opencode-runtime')+'/').href;
let network=0;
globalThis.fetch=Socket.prototype.connect=()=>{network++;throw Error('unexpected network');};
const probes=new Set(), seen=new WeakSet();
const hash=createHash('sha256');
const mark=obj=>hash.update(JSON.stringify(obj)+'\n');
let current,calls={prompt:0,insert:0,step:0,retry:0,context:0};
function note(site, ref, session) {
    const wanted=site==='retry'?current.next:current.model;
    const expected={providerID:wanted.provider,id:wanted.model};
    if(site==='context')expected.variant=current.effort;
    assert.deepEqual(ref,expected);
    assert.deepEqual(Object.keys(ref),Object.keys(expected));
    assert(!seen.has(ref),'native identity must not be reused across calls');
    seen.add(ref);
    if(site==='step'||site==='retry') assert.equal(session,current.session);
    mark([site,ref,session]);calls[site]++;
}
globalThis.__recordPrompt=event=>note('prompt',event.model);
globalThis.__readInsert=(fn,events,ref)=>{ note('insert',ref);return fn(events,ref); };
globalThis.__runStep=step=>({attempt(input){
    note('step',input.model.ref,input.sessionID);
    assert.equal(input.model.model.provider,current.model.provider);
    return step.attempt(input);
}});
globalThis.__readRetry=(sessionID,input)=>{note('retry',input.model,sessionID);return input;};
registerHooks({load(url,context,next) {
    const src=next(url,context);
    if(!url.startsWith(root))return src;
    const name=url.slice(root.length);
    const patch=(site,token,replacement)=>{
        const text=String(src.source);
        assert.equal(text.split(token).length,2,name);
        probes.add(site);
        return {...src,source:text.replace(token,replacement)};
    };
    if(name==='instructions.mjs')return patch('insert','toLLMMessages([','globalThis.__readInsert(toLLMMessages,[');
    if(name==='workflow.mjs')return patch('step','step.attempt({','globalThis.__runStep(step).attempt({');
    if(name==='retry.mjs')return patch('retry','decide(input)','decide(globalThis.__readRetry(sessionID,input))');
    if(['prompt.mjs','system-prompt.mjs'].includes(name) && String(src.source).includes('async function nativeSystemPrompt('))
        return patch('prompt','const ctx = {','globalThis.__recordPrompt(event); const ctx = {');
    return src;
}});
const {workflow}=await import(root+'workflow.mjs');
const {projectInstructions}=await import(root+'instructions.mjs');
const {nativeContext}=await import(root+'compaction.mjs');
const {nativeSystemPrompt}=await import(root+'prompt.mjs');
const {createRetryDelay}=await import(root+'retry.mjs');
assert.equal(probes.size,4);
const message=(id,role,text)=>({id,role,parts:[{part_id:id+'-1',payload:{Text:{text}}}],metadata:null});
const rows=[
    ['opencode-go','deepseek-v4.1-flash'],['openai-codex','gpt-6.1-sol'],['openai','gpt-6-astra'],
    ['anthropic','claude-sonnet-5-5'],['profile-X','vendor/alias:v1'],['profile-Y','vendor/alias:v1'],
    ['__proto__','constructor'],['профиль/λ','модель😸'],
];
const sessions=[undefined,null,{}, {session_id:null},{session_id:''},{session_id:'chat-1'},{session_id:'λ /корень:2'}];
const efforts=[undefined,null,'low','high'];
let cases=0;
for(const [provider,model] of rows)for(const conversation of sessions)for(const effort of efforts){
    const ref=Object.freeze({provider,model,providerID:'stale',id:'stale',variant:'stale',unknown:true});
    const execution_id='task-'+cases;
    const runtime={conversation,execution_id,model_ref:ref,reasoning:effort===undefined?undefined:{effort},instructions:[],max_input_tokens:12000};
    current={model:ref,next:{provider:'retry-'+provider,model:'retry-'+model},effort,session:conversation?.session_id??execution_id};
    const original={providerID:'former-provider',id:'prior',variant:'low'};
    const messages=[message('u','User','hi'),message('first','Assistant','hello'),message('old','Assistant','previous')];
    messages[2].metadata={opencode_model:original};
    const instruction={type:'synthetic',text:'A',metadata:{instruction:{paths:['path-a']}}};
    messages[0].metadata={'opencode/synthetic':[instruction,instruction,{...instruction,metadata:{instruction:{paths:['path-b']}}}]};
    const input={request:{model:ref,reasoning:runtime.reasoning},token_estimate:15,window_tokens:12000};
    const before=structuredClone([input,messages]);
    const spec={context:14000,input:9876,output:333,native_compaction:!!(cases%2)};
    const context=await nativeContext(input,messages,{models:{[provider+'/'+model]:spec,'stale/stale':{context:1}}});
    note('context',context.model.ref);
    assert.equal(context.messages[1].model,context.model.ref);
    assert.equal(context.messages[2].model,original);
    assert.equal(context.messages.at(-1).model,context.model.ref);
    assert.equal(context.model.model.id,model);
    assert.equal(context.model.model.provider,provider);
    assert.deepEqual(context.model.limit,{context:14000,input:9876,output:333});
    assert.equal(context.model.compaction?.type,spec.native_compaction?'native':undefined);
    mark([context.model.ref,context.model.limit,context.model.compaction]);
    const projected=projectInstructions(messages,ref);
    assert.equal(projected.length,5);
    assert.deepEqual(projectInstructions(projected,ref),projected);
    const prompt=await nativeSystemPrompt(ref,['read','edit'],cases%2?'fixture':undefined);
    assert.equal(typeof prompt,'string');
    mark([projected,prompt]);
    assert.deepEqual([input,messages],before);
    const ctl=new AbortController();
    const retry=await createRetryDelay({...runtime},ctl.signal);
    assert.equal(await retry({kind:'other',message:'terminal'}),undefined);
    const changing={...runtime};
    const schedule=await createRetryDelay(changing,ctl.signal);
    changing.model_ref={...current.next,providerID:'old',variant:'stale'};
    changing.conversation={session_id:'late-change'};
    const failed={kind:cases%2?'stream_disconnected':{retryable:{retry_delay_ms:1}},message:'retryable'};
    assert.equal(typeof await schedule(failed),'number'); // native jitter is not a route identifier
    ctl.abort(Error('stop'));
    await assert.rejects(schedule(failed),/stop/);
    const task={cwd:'/synthetic',text:'hi'};
    const output=await workflow({task,runtime,history:messages.slice(0,1)},{
        signal:new AbortController().signal,
        async hostCall(name,p){
            if(name==='host.events.emit')return {};
            if(name==='host.context.build')return {chunks:[],token_estimate:0};
            if(name==='host.tools.select')return {output:{tools:[],metadata:null}};
            if(name==='host.context.prepare')return {output:{messages:p.input.messages,changed:false},target:null};
            if(name==='host.model.stream.start'){
                assert.equal(p.request.cache.routing_key,conversation?.session_id??null);
                assert.equal(p.request.model,ref);
                mark([p.request.model,p.request.cache]);
                return {stream_id:'fake'};
            }
            if(name==='host.model.stream.next')return {type:'response',response:{finish_reason:'Stop',messages:[message('assistant','Assistant','ok')],tool_calls:[],usage:null}};
            if(name==='host.history.checkpoint')return {revision:null};
            throw Error('unexpected callback: '+name);
        },
    });
    assert.equal(output.status,'success',JSON.stringify(output.failure));
    mark(output);
    cases++;
}
assert.equal(network,0);
assert.deepEqual(calls,{prompt:cases*3,insert:cases*4,step:cases,retry:cases,context:cases});
console.log(JSON.stringify({cases,calls,sha256:hash.digest('hex')}));
