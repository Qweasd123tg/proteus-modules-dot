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
    return !url.endsWith('/model/opencode-provider/messages.mjs') ? original
        : {...original,source:Buffer.from(original.source).toString()+'\nexport { toolResult };\n'};
}});
const load=(tag,path)=>import(pathToFileURL(resolve(tag,path)).href);
async function open(tag){
    const {toolResult}=await load(tag,'model/opencode-provider/messages.mjs');
    const {nativeContext}=await load(tag,'workflow/opencode-runtime/compaction.mjs');
    return {toolResult,nativeContext};
}
const [before,after]=await Promise.all([open(left),open(right)]);
hook.deregister();
const hash=createHash('sha256');
let checks=0;
const key='fixture-read';
const call={id:key,name:'read',args:{path:'fixture-only'},surface:'function',raw_arguments:null};
const template={model:{provider:'opencode-go',model:'deepseek-v4.1-flash'},instructions:[],tools:[]};
const row=(id,role,payload)=>({id,role,parts:[{part_id:id+'-part',provenance:'runtime',scope:'conversation',payload}],metadata:null});
async function encode(api,kind,result){
    if(kind==='model')return api.toolResult(result);
    const c=await api.nativeContext({request:template},[
        row('assistant','Assistant',{ToolCall:{call}}),
        row('tool','Tool',{ToolResult:{result}}),
    ]);
    return c.messages[0].content[0].state;
}
async function get(f) {
    try {return {result:await f()};} catch (error){return {name:error.name,message:error.message,code:error.code};}
}
async function compare(label,f){
    const a=await get(()=>f(before)),b=await get(()=>f(after));
    assert.deepStrictEqual(b,a,label);
    assert.equal(JSON.stringify(b),JSON.stringify(a),label);
    hash.update(label+':'+JSON.stringify(a)+'\n');checks++;
    return b;
}
const txt={type:'text',text:'text λ🙂'};
const png={type:'image',mime_type:'image/png',data:'YWJj'};
const jpeg={type:'image',mime_type:'IMAGE/JPEG',data:'YWJj'};
const pdf={type:'image',mime_type:'application/pdf',data:'YWJj'};
const enumerated=[
    txt,png,jpeg,pdf,{type:'image',mime_type:42,data:'YQ=='},{type:'image',mime_type:'image/png',data:4},
    {type:'image',mime_type:'image/png'},{type:'text',text:null},{type:'text'},
    {type:'json',value:{small:'value'}},{type:'json',value:0},{type:'json',value:false},{type:'json',value:null},{type:'json'},
    {type:'unknown'},null,undefined,
];
const items=[[],undefined,null,{},true,'array-like',new Set([txt,png]),new Set([txt]),
    [,txt],[txt,,png],[png,txt], [txt,png,txt],...[...enumerated.entries()].flatMap(([i,item])=>[[item],[txt,item,png],[item,txt]])];
const r=(ok,output,error,content)=>({call_id:key,ok,output,error,content});
for(const [i,content] of items.entries())for(const out of ['',undefined,'Main output\n'])for(const ok of [true,false])
    for(const error of [undefined,null,'explicit failure'])for(const kind of ["model","compaction"]){
        await compare(kind+' array/payload '+i+' '+ok+' '+String(out)+' '+String(error),api=>
            encode(api,kind,r(ok,out,error,content)));
    }
for(const kind of ['model','compaction']){
    const good=(await compare(kind+' expected valid ordered contents',api=>encode(api,kind,r(true,'prefix',null,[txt,png,txt])))).result;
    const array=kind==='model'?good.value:good.content;
    assert.deepEqual(array,[
        {type:'text',text:'prefix'},txt,{type:'file',mime:'image/png',uri:'data:image/png;base64,YWJj'},txt,
    ]);
    const bad=(await compare(kind+' expected failure envelope',api=>encode(api,kind,r(false,'prefix',null,[png])))).result;
    if(kind==='model')assert.equal(bad.value.error.message,'Tool failed');
    else assert.equal(bad.error.message,'prefix');
}
const m=await compare('model still accepts canonical JSON tool attachments',api=>
    encode(api,'model',r(true,'prefix',null,[{type:'json',value:{bool:false}}])));
assert.deepEqual(m.result.value,[{type:'text',text:'prefix'},{type:'text',text:'{"bool":false}'}]);
const c=await compare('compaction still rejects JSON attachments',api=>
    encode(api,'compaction',r(true,'prefix',null,[{type:'json',value:{bool:false}}])));
assert.equal(c.message,'Unsupported canonical OpenCode tool-result content; only text and inline images are bridged');
const q=await compare('model still refuses unknown part with stable code',api=>
    encode(api,'model',r(true,'prefix',null,[{type:'future-only'}])));
assert.deepEqual(q,{name:'Error',message:'Unsupported model tool-result content: future-only',code:'OPENCODE_UNSUPPORTED_REQUEST'});
for(const kind of ['model','compaction'])for(const mode of ['text','image','json','unsupported','custom-each','throws','sparse']) {
    const access=api=>{
        const trace=[];
        const property=(field,val)=>{
            trace.push(field);
            if(mode==='throws'&&field==='mime_type')throw Error('fixture image read failed');
            return val;
        };
        const attachment={
            get type(){return property('type',({unsupported:'other',throws:'image','custom-each':'text',sparse:'text'})[mode]??mode);},
            get text(){return property('text','toy');},get data(){return property('data','YQ==');},
            get mime_type(){return property('mime_type','image/png');},get value(){return property('value',{persist:true});},
        };
        const blocks=mode==='custom-each'?{
            forEach(fn){trace.push('custom-for-each',String(fn(attachment)));},
            *[Symbol.iterator](){trace.push('custom-iterator');yield attachment;},
        }:mode==='sparse'?[,attachment]:[attachment];
        const result={
            get call_id(){return property('call_id',key);},get output(){return property('output','leading');},
            get content(){return property('content',blocks);},get ok(){return property('ok',false);},get error(){return property('error',null);},
        };
        return get(()=>encode(api,kind,result)).then(v=>({trace,outcome:v}));
    };
    const observed=(await compare(kind+' property/iteration '+mode,access)).result;
    if(mode==='custom-each') {
        if(kind==='model') assert.ok(observed.trace.includes('custom-iterator')&&!observed.trace.includes('custom-for-each'));
        else assert.deepEqual(observed.trace.slice(observed.trace.indexOf('custom-for-each'),observed.trace.indexOf('custom-for-each')+2),
            ['custom-for-each','undefined']);
    }
}
const circular={};circular.back=circular;
for(const value of [circular,1n]) {
    await compare('model JSON errors',api=>encode(api,'model',r(true,'prefix',null,[{type:'json',value}])));
    await compare('compaction prior JSON refusal',api=>encode(api,'compaction',r(true,'prefix',null,[{type:'json',value}])));
}
console.log(left,right,checks,hash.digest('hex'));
