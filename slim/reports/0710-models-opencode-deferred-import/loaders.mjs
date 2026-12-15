// Test the isolated installed adapter's cold import gates without any provider IO.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { readFile } from 'node:fs/promises';
import { realpathSync } from 'node:fs';
import { Socket } from 'node:net';
import { setImmediate as turn } from 'node:timers/promises';
import { pathToFileURL } from 'node:url';

const root=pathToFileURL(realpathSync(process.argv[2]+'/share/opencode-runtime')+'/').href;
const mode=process.argv[3];
assert(['coalesce','reject','bad-message','bad-response'].includes(mode));
let network=0;
globalThis.fetch=Socket.prototype.connect=()=>{ network++;throw Error('unexpected network'); };
const counters={messages:0,response:0,resolver:0,streamGate:0,resolverGate:0,credential:0,adapterResolve:0,stream:0};
const imports={stream:Promise.withResolvers(),runtime:Promise.withResolvers()};
globalThis.__entered=(kind)=>{ counters[kind]++; };
globalThis.__import=async(kind,load)=>{
    const call=++counters[kind];
    if(call===1){
        await imports[kind==='resolver'?'runtime':'stream'].promise;
        if(mode==='reject' && kind!=='response') throw Error('fixture import failed: '+kind);
        if(mode.startsWith('bad-') && (kind==='resolver'||kind===mode.slice(4).replace(/^message$/,'messages'))) return {};
    }
    return load();
};
const sdk=root+'workflow/opencode-runtime/node_modules/';
const seen=[];
registerHooks({load(url,context,next){
    const result=next(url,context);
    if(url.endsWith('/model-resolver.js') || (url.startsWith(root+'model/opencode-provider/') && /\/(messages|response)\.mjs$/.test(url))) seen.push(url.slice(url.lastIndexOf('/')+1));
    if(!url.startsWith(root+'model/opencode-provider/'))return result;
    let content=String(result.source);
    const replace=(old,fresh)=>{
        assert.equal(content.split(old).length,2,url+': '+old);
        content=content.replace(old,fresh);
    };
    if(url.endsWith('/adapter.mjs')){
        for(const k of ['messages','response']){
            const old="import('./"+k+".mjs')";
            replace(old,"globalThis.__import('"+k+"', () => "+old+")");
        }
        replace("const [{ toNativeRequest }, { NativeResponseCollector }] =", "globalThis.__entered('streamGate'); const [{ toNativeRequest }, { NativeResponseCollector }] =");
    } else if(url.endsWith('/runtime.mjs')){
        const old="import('../../workflow/opencode-runtime/node_modules/@opencode/core/dist/model-resolver.js')";
        replace(old,"globalThis.__import('resolver', () => "+old+")");
        replace("const resolveModel = nativeResolveModel", "globalThis.__entered('resolverGate'); const resolveModel = nativeResolveModel");
    }
    return {...result,source:content};
}});
const [{ modelExport }, { createNativeRuntime }, { LanguageModel }]=await Promise.all([
    import(root+'model/opencode-provider/adapter.mjs'),
    import(root+'model/opencode-provider/runtime.mjs'),
    import(sdk+'@opencode/ai/dist/index.js'),
]);
const id='deepseek-v4.1-flash',secret='synthetic-key-unused';
const seed=JSON.parse(await readFile(new URL('model/opencode-provider/catalog-seeds/opencode-go.a177c5468699a3ce48b27bc417847a0804af1564.json',root)));
const {mkdtemp,writeFile,rm}=await import('node:fs/promises');
const {tmpdir}=await import('node:os');
const {join}=await import('node:path');
const temp=await mkdtemp(join(tmpdir(),'deferred-models-'));
const modelFile=join(temp,'catalog.json');
await writeFile(modelFile,JSON.stringify(seed));
try {
    const runtime=createNativeRuntime({provider:'opencode-go',models_file:modelFile});
    const noSignal=new AbortController().signal;
    const binding={slot:'model',module_id:'synthetic',contract_version:'v1',module_config:{provider:'opencode-go'}};
    const model=LanguageModel.make({id,provider:'fixture',route:{}});
    const adapter=modelExport(binding,{
        runtime:{ resolve: async (modelID,effort,credential)=>{
            counters.adapterResolve++;
            assert.equal(modelID,id);
            assert.equal(effort,'high');
            assert.equal(credential.key,secret);
            return {model,modelInfo:{providerID:'opencode-go'}};
        }, describe:runtime.describe,catalog:runtime.catalog},
        credential:async ()=>{ counters.credential++;return {type:'key',key:secret};},
        stream:async (request,signal,accept)=>{
            assert.equal(request.model.id,id);
            const prompt=request.messages.at(-1).content[0].text;
            signal.throwIfAborted();
            counters.stream++;
            await accept({type:'text-delta',id:'text',text:prompt});
            await accept({type:'finish',reason:{normalized:'stop'}});
        },
    });
    const request={model:{provider:'synthetic', model:id},reasoning:{effort:'high'}, response_format:'Text',
        tool_choice:'None',instructions:[],tools:[],limits:{},sampling:{},cache:{},client_metadata:{session_id:'fixture'}};
    const invoke=(value,signal=noSignal,operation='Complete')=>{
        const messages=[{id:'fixture',role:'User',parts:[{payload:{Text:{text:value}}}]}];
        return adapter.invoke('stream',{request:{...request,operation,messages},stream:false},{
            signal,hostCall:()=>{throw Error('unexpected host call');},
        });
    };
    const verify=(result,text)=>{
        assert.equal(result.terminal.kind,'response');
        assert.equal(result.event_count,0);
        const r=result.terminal.response;
        assert.equal(r.finish_reason,'Stop');
        assert.equal(r.messages[0].parts[0].payload.Text.text,text);
        assert.equal(r.messages[0].metadata.opencode_native.parts[0].type,'text');
    };
    const reject=(result,want)=>{
        assert.equal(result.event_count,0);
        assert.equal(result.terminal.kind,'request_error');
        assert.equal(result.terminal.failure.kind,want);
        assert.deepEqual(result.terminal.failure.completed_messages,[]);
        assert(!result.terminal.failure.message.includes('fixture import failed'));
    };
    const resolve=(signal=noSignal,effort='high')=>runtime.resolve(id,effort,{type:'key',key:secret},signal);
    const verifyResolved=({model,modelInfo})=>{
        assert.equal(model.id,id);
        assert.equal(modelInfo.id,id);
        assert.equal(modelInfo.providerID,'opencode-go');
    };
    const prep=await Promise.all([runtime.info(id,noSignal),adapter.invoke('catalog',null,{signal:noSignal}),adapter.invoke('describe',{model:{model:id}},{signal:noSignal})]);
    assert.equal(prep[0].id,id);
    assert(prep[1].models.some(m=>m.id===id));
    assert.equal(prep[2].adapter_id,'opencode');
    await assert.rejects(resolve(noSignal,'unavailable-effort'),/Unsupported OpenCode reasoning effort/);
    reject(await invoke('before',AbortSignal.abort(Error('canceled'))),'interrupted');
    reject(await invoke('compact',noSignal,'Compact'),'other');
    assert(Object.values(counters).every(n=>n===0));
    assert.deepEqual(seen,[]);

    const total=17;
    const controllers=Array.from({length:total},()=>new AbortController());
    const stream=controllers.map((c,i)=>invoke('first/'+i,c.signal));
    const resolves=controllers.map((c)=>resolve(c.signal));
    // Keep rejection handlers attached while each import barrier is released separately.
    const resolverResults=Promise.allSettled(resolves);
    for(const deadline=Date.now()+10000;counters.resolverGate<total && Date.now()<deadline;)await turn();
    assert.deepEqual(counters,{messages:1,response:1,resolver:1,streamGate:total,resolverGate:total,credential:0,adapterResolve:0,stream:0});
    const stopped=controllers.map((c,i)=>i%4===0?(c.abort(Error('stopped '+i)),i):null).filter(i=>i!==null);
    imports.stream.resolve();
    const streamResults=await Promise.all(stream);
    assert.equal(counters.resolver,1,'independent native resolver gate');
    assert(seen.every(x=>x!=='model-resolver.js'));
    for(const [i,row] of streamResults.entries()){
        if(stopped.includes(i))reject(row,'interrupted');
        else if(mode==='coalesce')verify(row,'first/'+i);
        else reject(row,'other');
    }
    const active=total-stopped.length;
    assert.deepEqual([counters.credential,counters.adapterResolve,counters.stream],
        Array(3).fill(mode==='coalesce'?active:0));
    imports.runtime.resolve();
    const firstResolve=await resolverResults;
    for(const [i,row] of firstResolve.entries()){
        if(mode==='coalesce'&&!stopped.includes(i)){
            assert.equal(row.status,'fulfilled');verifyResolved(row.value);
        }else{
            assert.equal(row.status,'rejected');
            assert.match(String(row.reason),mode==='reject'?/fixture import failed: resolver/:mode.startsWith('bad-')?/Invalid OpenCode model resolver/:/stopped /);
        }
    }

    const warmOrRetry=await Promise.all([invoke('try-again'), resolve()]).catch(error=>{
        assert.fail('An import failure must not poison the next attempt: '+error);
    });
    verify(warmOrRetry[0],'try-again');
    verifyResolved(warmOrRetry[1]);
    const beforeWarm={...counters};
    for(let i=0;i<120;i++){
        const before=counters.credential;
        const warm=invoke('warm/'+i);
        // No extra Promise turn between stream entry and selecting the credential.
        assert.equal(counters.credential,before+1);
        verify(await warm,'warm/'+i);
        verifyResolved(await resolve());
    }
    assert.deepEqual([counters.messages,counters.response,counters.resolver],Array(3).fill(mode==='coalesce'?1:2));
    assert.deepEqual([counters.credential,counters.adapterResolve,counters.stream],
        Array(3).fill(121+(mode==='coalesce'?active:0)));
    const actual=seen.filter(x=>['messages.mjs','response.mjs','model-resolver.js'].includes(x)).sort();
    assert.deepEqual(actual,['messages.mjs','model-resolver.js','response.mjs']);
    assert.equal(network,0);
    console.log(JSON.stringify({mode,total,cancelled:stopped.length,beforeWarm,counters,actual}));
} finally {
    await rm(temp,{recursive:true});
}
