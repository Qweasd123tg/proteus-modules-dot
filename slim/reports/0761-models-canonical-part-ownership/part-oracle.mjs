import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { Socket } from 'node:net';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';

const [left,right]=process.argv.slice(2);
globalThis.fetch=Socket.prototype.connect=()=>{throw Error('unexpected network');};
const hook=registerHooks({load(url,ctx,next){
    const original=next(url,ctx);
    const name=url.endsWith('/workflow/opencode-runtime/workflow.mjs')?'withContext'
        :url.endsWith('/workflow/opencode-runtime/compaction.mjs')?'canonicalPrompt':null;
    return !name?original:{...original,source:Buffer.from(original.source).toString()+'\nexport { '+name+' };\n'};
}});
const read=(tag,path)=>import(pathToFileURL(resolve(tag,path)).href);
async function open(tag) {
    const {canonical}=await read(tag,'components/module-runtime-js/canonical.mjs');
    const {withContext}=await read(tag,'workflow/opencode-runtime/workflow.mjs');
    const {canonicalPrompt}=await read(tag,'workflow/opencode-runtime/compaction.mjs');
    const {projectInstructions}=await read(tag,'workflow/opencode-runtime/instructions.mjs');
    return {canonical,withContext,canonicalPrompt,projectInstructions};
}
const [before,after]=await Promise.all([open(left),open(right)]);
hook.deregister();
const hash=createHash('sha256');
let checks=0;
const UUID4=/\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/g;
const UUID5=/^[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const Model={provider:'openai',model:'gpt-fixture'};
function get(f) {
    try {return {result:f()};} catch (error) {return {name:error.name,message:error.message};}
}
function compare(label,f) {
    const a=get(()=>f(before)),b=get(()=>f(after));
    const encode=value=>{
        const uuids=new Map();
        return JSON.stringify(value).replace(UUID4,id=>uuids.get(id)??uuids.set(id,'<id'+uuids.size+'>').get(id));
    };
    assert.equal(encode(b),encode(a),label);
    hash.update(label+':'+encode(a)+'\n');checks++;
    return b;
}
const row=(id,role,text,metadata=null)=>({id,role,phase:null,
    parts:[{part_id:id+'-part',provenance:'user',scope:'conversation',payload:{Text:{text}}}],
    name:null,tool_call_id:null,metadata});
const fixture=(source)=>({ source, path:'/fixture/path', content:'данные 📝', render_mode:'verbatim', score:null, metadata:null });
const canonicalPayloads=[
    {Text:{text:'old'}},
    {ToolResult:{result:{call_id:'r1',ok:true,output:'toy'}}},
    {Context:{chunk:fixture('source')}},
    {Opaque:{format:'fixture',data:{some:true}}},
];
for(const role of ['User','Assistant','Tool','System',null])for(const payload of canonicalPayloads)
    for(const provenance of ['user','tool','runtime','compactor',undefined]){
        const r=compare('fixed canonical identity',api=>{
            const order=[];
            const binding={get message_id(){order.push('message_id');return 'bound-message';},
                get part_id(){order.push('part_id');return 'bound-part';}};
            const value=api.canonical(role,payload,provenance,binding);
            assert.equal(value.parts[0].payload,payload);
            return {value,order};
        }).result;
        assert.deepEqual(r.order,['message_id','part_id']);
        assert.deepEqual(Object.keys(r.value.parts[0]),['part_id','provenance','scope','payload']);
        assert.deepEqual(r.value.parts[0],{part_id:'bound-part',provenance,scope:'conversation',payload});
    }
for(const length of [0,1,2,8,40]) for(const role of ['User','Tool','Assistant']) for(const beforeRows of [0,1,4]) {
    const chunks=Array.from({length},(_,i)=>fixture('source-'+i));
    const rows=Array.from({length:beforeRows},(_,i)=>row('before-'+i,'System','existing context'));
    rows.push(row('anchor',role,'question',{old:true}),row('after','Assistant','previous'));
    const out=compare('context projection',api=>{
        const original=JSON.stringify(rows);
        const answer=api.withContext(rows,chunks);
        assert.equal(JSON.stringify(rows),original);
        if (!length) assert.equal(answer,rows);
        if (length&&role==='User') {
            const projected=answer[beforeRows];
            assert.equal(projected.role,'User');
            assert.equal(projected.metadata,null);
            assert.match(projected.id,UUID5);
            for(let i=0;i<length;i++){
                const part=projected.parts[i];
                assert.match(part.part_id,UUID5);
                assert.equal(part.payload.Context.chunk,chunks[i]);
                assert.deepEqual(Object.keys(part),['part_id','provenance','scope','payload']);
                assert.equal(part.scope,'request');
                assert.equal(part.provenance,'context_builder');
            }
            assert.equal(answer[beforeRows+1],rows[beforeRows]);
        }
        return answer;
    });
    if (length&&role!=='User') assert.equal(out.message,'OpenCode conversation has no user message');
    else assert.ok(Array.isArray(out.result),out.message);
}
const synthetic=(i,path)=>({type:'synthetic', text:'Instruction-№'+i,
    metadata:{instruction:{paths:[path]}}});
for(const length of [0,1,3,8,10])for(const skip of [1,4,8])for(const route of ['message','result']){
    const rows=Array.from({length},(_,i)=>{
        const s=synthetic(i,'fixture-'+(i%skip));
        return route==='message'?row('m'+i,'User','request',{['opencode/synthetic']:[s]}):{
            ...row('m'+i,'Tool','read'),
            parts:[{part_id:'saved-'+i,provenance:'tool',scope:'conversation',payload:{ToolResult:{result:{call_id:'c'+i,metadata:{['opencode/synthetic']:[s]}}}}}],
        };
    });
    const observed=compare('synthetic instruction dedup and scope',api=>{
        const original=JSON.stringify(rows);
        const result=api.projectInstructions(rows,Model);
        assert.equal(JSON.stringify(rows),original);
        assert.deepEqual(api.projectInstructions(result,Model),result);
        const parts=result.filter(m=>m.metadata?.["opencode/instruction_projection"]);
        assert.equal(parts.length,Math.min(length,skip));
        for(const message of parts) {
            assert.match(message.id,UUID5);
            assert.equal(message.role,'User');
            const [part]=message.parts;
            assert.equal(part.scope,'request');
            assert.equal(part.provenance,'context_builder');
            assert.match(part.part_id,UUID5);
        }
        return result;
    });
    assert.ok(Array.isArray(observed.result),observed.message);
}
const nativeParts=[
    {type:'text',text:'payload'}, {type:'reasoning',text:'deliberation'},
    {type:'tool-call',id:'fixture-call',name:'read',input:{path:'fixture-only'}},
    {type:'tool-result',id:'fixture-call',result:{type:'content',value:[{type:'text',text:'toy data'}]}},
    {type:'media',media:{mediaType:'image/png',data:'YQ=='}},
];
for (const role of ['system','user','assistant','tool','invalid'])for (const n of [0,1,2,4,8,40])for (const offset of [0,1,2,3,4]) {
    const content=Array.from({length:n},(_,i)=>nativeParts[(i+offset)%nativeParts.length]);
    const out=compare('compaction payload and assembled ids',api=>api.canonicalPrompt({role,content}));
    const message=out.result;
    assert.equal(message.parts.length,n);
    assert.equal(new Set([message.id,...message.parts.map(p=>p.part_id)]).size,n+1);
    for(const part of message.parts) {
        assert.deepEqual(Object.keys(part),['part_id','provenance','scope','payload']);
        assert.equal(part.scope,'conversation');
        assert.equal(part.provenance,'runtime');
    }
}
for (const place of [0,1,3]) {
    const content=nativeParts.slice();
    content[place]={type:'invalid'};
    assert.equal(compare('late invalid part refusal',api=>api.canonicalPrompt({role:'assistant',content})).message,
        'Unsupported upstream compaction prompt content invalid');
}
console.log(left,right,checks,hash.digest('hex'));
