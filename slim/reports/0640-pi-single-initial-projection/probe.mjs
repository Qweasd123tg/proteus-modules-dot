/** node probe.mjs PREFIX [rows]; real installed Pi SDK, local host, no requests to a provider. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { registerHooks } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const entry=pathToFileURL(resolve(process.argv[2], 'share/pi-runtime/workflow/pi-runtime/loop.mjs')).href;
const rows=Number(process.argv[3] || 50000);
assert(Number.isInteger(rows)&&rows>=2&&rows%2===0);
const hash=createHash('sha256');
let total=0, frames=0, errors=0, checks=0, toolRuns=0;
const conversions=[];
globalThis.__projected=0;
// Count only calls to Proteus' Pi projection. Don't instrument SDK behavior or time this run.
registerHooks({ load(url, ctx, next) {
    const result=next(url,ctx);
    if (!url.endsWith('/components/pi-runtime-js/messages.mjs')) return result;
    const key='export function piMessage(message, model, names, onLocalUserImage) {';
    const code=Buffer.from(result.source).toString();
    assert(code.includes(key));
    return {...result,source:code.replace(key,key+' globalThis.__projected++;')};
}});
const {workflow}=await import(entry);
const row=(n,role,payload={Text:{text:'read the file'}},metadata=null)=>({
    id:'row'+n,role,phase:null,name:null,tool_call_id:null,metadata,
    parts:[{part_id:'p'+n,provenance:role==='User'?'user':'model',scope:'conversation',payload}]
});
const call={id:'r1',name:'read',args:{path:'note'},surface:'function',raw_arguments:null};
const result={call_id:'r1',ok:true,output:'test result',error:null,content:[],metadata:null};
const spec={name:'read',description:'local read stub',input_schema:{type:'object',properties:{path:{type:'string'}},required:['path']}};
const long=Array.from({length:rows},(_,i)=>row(i,i%2?'User':'Assistant'));
const a=row(0,'Assistant'),u=row(1,'User'),h=[a,u];
const histories=[
    [], [u], [a], [row(1,'System')], [row(1,'Developer'),u], h,
    [row(0,'Assistant',{ToolCall:{call}}),row(1,'Tool',{ToolResult:{result}}),row(2,'User')],
    [row(0,'Assistant',{ToolCall:{call}}),row(1,'Tool',{ToolResult:{result}})],
    [row(1,'User',{FileRef:{content:'old\nfile'}}),row(2,'User',{Image:{image:{data:'YWJj',mime_type:'image/png'}}})],
    [row(0,'Assistant',{Reasoning:{text:'careful',signature:'abc'}},{pi_usage:{input_tokens:100,output_tokens:8}}),u],
    [row(0,'Assistant',{Opaque:{format:'pi/thinking',data:{type:'thinking',redacted:true,thinking:'secret'}}}),u],
    [row(0,'Assistant',undefined,{pi_native:{header:{usage:{totalTokens:22}}}}),u],
    [row(0,'Assistant',undefined,{pi_native:{role:'assistant',content:[{type:'text',text:'old'}],usage:{totalTokens:22}}}),u],
    [row(0,'Assistant',undefined,{pi_native:{header:{role:'custom'}}}),u],
    [row(0,'Assistant',undefined,{pi_native:{header:{role:'branchSummary',summary:'branch'}}}),u],
    [row(0,'Assistant',undefined,{pi_native:{header:{role:'compactionSummary',summary:'compact'}}}),u],
    [row(0,'Assistant',undefined,{pi_native:{header:{role:'extension'}}}),u],
];
async function trial(src,anchor,mode,provider='openai-codex') {
    const history=structuredClone(src);
    const go=provider==='opencode-go';
    const runtime={model_ref:{provider:go?'go':'openai_codex',model:go?'deepseek-v4.1-flash':'gpt-6.1-sol'},reasoning:{effort:'high',summary:true},instructions:[]};
    if(anchor)runtime.model_context=[{kind:'usage',last_tokens:42}];
    const ids=new Map(), estimates=[];
    let sampled, step=0, firstCount, ackCount=0;
    const controller=new AbortController();
    function record(frame) {
        const json=JSON.stringify(frame).replaceAll(resolve(process.argv[2]), '<PREFIX>').replace(/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}/g,id=>{
            if(!ids.has(id))ids.set(id,'#'+ids.size);
            return ids.get(id);
        });
        hash.update(json+'\n'); total+=Buffer.byteLength(json)+1;frames++;
    }
    globalThis.__projected=0;
    const answer=await workflow({task:{cwd:'/work',text:'read the file'},history,runtime},{
        catalogProvider:provider,signal:controller.signal,
        async hostCall(method,p) {
            record([method,p]);
            switch(method) {
                case 'host.events.emit':return {};
                case 'host.context.build':return {chunks:[]};
                case 'host.tools.select':
                    if(mode==='cancel')controller.abort();
                    return {output:{tools:[spec]}};
                case 'host.context.prepare':{
                    firstCount??=globalThis.__projected;
                    estimates.push(p.input.token_estimate);
                    if(!step&&mode==='replace')
                        return {output:{changed:true,messages:[row(9,'User')],summary:'summary',user_message_replacements:[]},target:'new'};
                    return {output:{changed:false,messages:p.input.messages},target:null};
                }
                case 'host.model.stream.start':{
                    const tool=step++===0 && ['tool','replace','ack','refuse'].includes(mode);
                    sampled={messages:[row(15+step,'Assistant',tool?{ToolCall:{call}}:{Text:{text:'done'}})],
                        tool_calls:tool?[call]:[],finish_reason:tool?'ToolCalls':'Stop',usage:{input_tokens:100,output_tokens:8}};
                    return {stream_id:'test'};
                }
                case 'host.model.stream.next': return {type:'response',response:sampled};
                case 'host.history.checkpoint':
                    ackCount++;
                    if(mode==='refuse')throw new Error('local checkpoint refused');
                    if(mode==='ack'&&ackCount===1)return {revision:1,history:p.history,messages:[row(93,'User')]};
                    return {revision:null};
                case 'host.tools.execute':toolRuns++;return result;
                default:throw new Error('unexpected method '+method);
            }
        }
    });
    record(['return',answer,history]);
    checks++;
    if(answer.status==='error')errors++;
    if(mode==='tail'){assert.equal(answer.status,'success');assert.deepEqual(estimates,[6]);}
    if(mode==='long') {
        assert.deepEqual(estimates,[anchor?46:4*rows]);conversions.push({anchor,firstCount});
    }
    if(mode==='ok'||mode==='long'||mode==='tool'||mode==='replace'||mode==='ack')assert.equal(answer.status,'success',JSON.stringify(answer.failure));
    if(mode==='tool'||mode==='replace'||mode==='ack'){
        assert.equal(step,2);assert.equal(estimates[1],mode==='ack'?7:111);
    }
    if(['cancel','refuse','bad'].includes(mode))assert.equal(answer.status,'error');
}
for(const provider of ['openai-codex','opencode-go'])for(const anchor of [false,true]) {
    for(const src of histories)for(const mode of ['ok','tool','replace','ack'])await trial(src,anchor,mode,provider);
    await trial([row(1,'Tool',{ToolResult:{result:{...result,ok:false,error:'failed 123'}}})],anchor,'tail',provider);
    for(const mode of ['cancel','refuse']) await trial(h,anchor,mode,provider);
    for(const src of [[row(1,'Unknown')],[row(1,'User',{Unexpected:{}})],[row(1,'User',{ToolResult:{result:{...result,content:[{type:'bad'}]}}})]])await trial(src,anchor,'bad',provider);
}
for(const anchor of [false,true])await trial(long,anchor,'long');
console.log(JSON.stringify({checks,errors,frames,toolRuns,bytes:total,sha256:hash.digest('hex'),rows,conversions}));
