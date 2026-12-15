/** node --expose-gc first.mjs BEFORE AFTER [pairs] [evenRows]. No HTTP or provider calls. */
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const pairs=Number(process.argv[4]||6);
const n=Number(process.argv[5]||50000);
assert(Number.isInteger(pairs)&&pairs>0&&n>=2&&n%2===0&&globalThis.gc);
const loops=[];
for (const prefix of process.argv.slice(2,4)) {
    const {workflow}=await import(pathToFileURL(resolve(prefix,'share/pi-runtime/workflow/pi-runtime/loop.mjs')).href);
    loops.push(workflow);
}
const input=Array.from({length:n},(_,i)=>({id:'r'+i,role:i%2?'User':'Assistant',metadata:null,parts:[{payload:{Text:{text:'read the file'}}}]}));
async function run(loop,usage,history) {
    const signal=new AbortController().signal;
    const runtime={instructions:[],model_ref:{provider:'openai_codex',model:'gpt-6.1-sol'},reasoning:{effort:'high'}};
    if(usage)runtime.model_context=[{kind:'usage',last_tokens:42}];
    const task={cwd:'/work',text:'read the file'};
    globalThis.gc();
    const before=process.memoryUsage().heapUsed;
    const start=performance.now();
    let sample;
    const result=await loop({task,history,runtime},{signal,async hostCall(method,params) {
        if(method==='host.context.build')return {chunks:[]};
        if(method==='host.events.emit')return {};
        if(method==='host.tools.select')return {output:{tools:[]}};
        if(method==='host.context.prepare') {
            sample={ms:performance.now()-start,heap:(process.memoryUsage().heapUsed-before)/1048576};
            assert.equal(params.input.token_estimate,usage?46:4*history.length);
            throw new Error('stop before model');
        }
        throw new Error(method);
    }});
    assert.equal(result.failure.message,'stop before model');
    return sample;
}
for (const loop of loops) for(const usage of [false,true])await run(loop,usage,input.slice(0,Math.min(n,2000)));
for (const usage of [false,true]) {
    const data=[];
    for(let j=0;j<pairs;j++) {
        const samples=[];
        for(const i of [j%2,1-j%2])samples[i]=await run(loops[i],usage,input);
        data.push(samples);
    }
    console.log(JSON.stringify({n,usage,data}));
}
