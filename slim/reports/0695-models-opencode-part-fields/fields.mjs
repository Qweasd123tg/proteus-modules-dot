// Compare installed JS adapters against each other, a fixed field contract and the pinned SDK.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { Socket } from 'node:net';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
globalThis.fetch = Socket.prototype.connect = () => { throw Error('unexpected network'); };
assert.equal(process.argv.length, 4);
const pair=await Promise.all(process.argv.slice(2).map(async prefix=>{
  const load=relative=>import(pathToFileURL(resolve(prefix,'share/opencode-runtime',relative)));
  const {LanguageModel}=await load('workflow/opencode-runtime/node_modules/@opencode/ai/dist/index.js');
  const {NativeResponseCollector}=await load('model/opencode-provider/response.mjs');
  const {toNativeRequest}=await load('model/opencode-provider/messages.mjs');
  const model=LanguageModel.make({id:'fixture',provider:'fixture',route:{}});
  const read=async messages=>(await toNativeRequest({response_format:'Text',tool_choice:'None',messages,
      tools:[],instructions:[],limits:{},sampling:{},cache:{}},model)).messages;
  return {NativeResponseCollector,read};
}));
const counters={reads:0,malformed:0,mismatch:0,recorded:0,blocked:0};
const hash=createHash('sha256');
function compare(a,b) {
    // Independent SDK installs construct different Message prototypes. Compare data, including undefined keys.
    assert.deepEqual(structuredClone(a),structuredClone(b));
    assert.equal(JSON.stringify(a),JSON.stringify(b));
    hash.update(JSON.stringify(a)+'\n');
}
const fields=['providerMetadata','metadata','cache','encrypted','namespace','providerExecuted'];
const carried=['providerMetadata','namespace','providerExecuted'];
const base={providerMetadata:{opaque:{signed:'+/δ=',nested:{marker:'fixture'}}},metadata:{n:2},cache:{type:'ephemeral',ttlSeconds:0},
            encrypted:'legacy',namespace:'workspace',providerExecuted:false};
const uuid=/\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/g;
function normalized(x) {
    const seen=new Map();
    return JSON.stringify(x).replace(uuid,match=>{
        if (!seen.has(match)) seen.set(match,'id:'+seen.size);
        return seen.get(match);
    });
}
const shapes=[
 ['text','Assistant',{Text:{text:'canonical'}}],
 ['reasoning','Assistant',{Reasoning:{text:'think',signature:null}}],
 ['reasoning','Assistant',{Reasoning:{text:'think',signature:'preferred'}}],
 ['reasoning','Assistant',{ReasoningSummary:{text:'summary'}}],
 ['media','User',{Image:{image:{data:'eA==',mime_type:'image/png'}}}],
 ['tool-call','Assistant',{ToolCall:{call:{id:'call',name:'lookup',args:{term:'fixed'},surface:'function',raw_arguments:'{bad'}}}],
 ['tool-result','Tool',{ToolResult:{result:{call_id:'call',ok:true,output:'actual',content:[]}}}],
];
function maskFields(mask,mode) {
    const selected={};
    fields.forEach((k,i)=>{
        if(mask&(1<<i)) selected[k]=mode==='null'?null:mode==='undefined'?undefined:base[k];
    });
    return selected;
}
async function historical({read},shape,mask,mode) {
    const [type,role,payload]=shape;
    const visible=maskFields(mask,mode);
    const wrong=mode==='mismatch';
    const props={type:wrong?'unsupported-type':type,name:'stale',input:{term:'stale'},text:'stale',media:'stale',
        result:{value:'stale'},future:'stale',id:'stale',native:{info:'stale'}};
    const raw=Object.freeze(mode==='inherited'?Object.assign(Object.create(visible),props):{...props,...visible});
    const reads=[];
    const block=new Proxy(raw,{get(t,k) {
        reads.push(k);assert(k==='type'||fields.includes(k));return Reflect.get(t,k);
    },ownKeys(){throw Error('provider part must not be enumerated');}});
    const msg={id:'msg',role,name:'lookup',parts:[{payload}],metadata:{opencode_native:{parts:[block]}}};
    const relevant=fields.filter(k=>['metadata','cache','providerMetadata'].includes(k)||
        (k==='encrypted'&&type==='reasoning'&&!payload.Reasoning?.signature)||
        (['namespace','providerExecuted'].includes(k)&&type.startsWith('tool-')));
    const bad=mode==='null'&&relevant.some(k=>Object.hasOwn(visible,k));
    let messages,error;
    try {messages=await read([msg]);}catch(e){error=[e.code??null,e.message];}
    const expectedReads=['type'];
    if(!wrong)for (const k of fields) {
        expectedReads.push(k);
        if(visible[k]!==undefined)expectedReads.push(k);
    }
    assert.deepEqual(reads,expectedReads);
    if (wrong)assert.deepEqual(error,['OPENCODE_UNSUPPORTED_REQUEST','Native history part type does not match canonical content']);
    else if(bad) assert.deepEqual(error,[null,'Schema validation failed'],[type,mask,mode].join('/'));
    else {
        assert(!error,JSON.stringify([type,mask,mode,error]));
        const content=messages[0].content[0];
        assert.equal(content.type,type);
        assert(!JSON.stringify(content).includes('stale'));
        if(type==='text')assert.equal(content.text,'canonical');
        if(type==='tool-call') {
            assert.equal(content.name,'lookup');assert.equal(content.id,'call');
            assert.deepEqual(content.input,{term:'fixed'});
        }
        if(type==='reasoning' && payload.Reasoning?.signature)assert.equal(content.encrypted,'preferred');
        for(const k of relevant) assert.equal(JSON.stringify(content[k]),JSON.stringify(visible[k]),k);
    }
    return {status:wrong?'mismatch':bad?'malformed':'reads',reads,error,messages};
}
for (const shape of shapes) for (const mode of ['regular','inherited','undefined','null','mismatch']) {
    for(let mask=0;mask<64;mask++) {
        const [a,b]=await Promise.all(pair.map(api=>historical(api,shape,mask,mode)));
        compare(a,b);counters[a.status]++;
    }
}
async function stream({NativeResponseCollector,read},mask,mode,kind) {
    const collector=new NativeResponseCollector('assistant');
    const extras=maskFields(mask,mode);
    const events=[];
    if(kind!=='tool') {
        events.push(collector.push({type:'reasoning-delta',id:'same',text:'reason',...extras}));
        events.push(collector.push({type:'text-delta',id:'same',text:'canonical',...extras}));
    }
    if(kind!=='text')events.push(collector.push({type:'tool-call',id:'same',name:'lookup',input:{term:'fixed'},...extras}));
    // Inject extra read-only fields into the internal fixture too, not just the input event.
    for (const block of collector.blocks.values()) {
        for (const k of ['metadata','encrypted','cache','futureField']) {
            Object.defineProperty(block,k,{get(){throw Error('should not save '+k);},enumerable:true});
        }
    }
    events.push(collector.push({type:'finish',reason:{normalized:kind==='text'?'stop':'tool-calls'}}));
    const reply=JSON.parse(JSON.stringify(collector.finish()));
    const parts=reply.messages[0].metadata.opencode_native.parts;
    assert.deepEqual(parts.map(p=>p.type),kind==='tool'?['tool-call']:kind==='text'?['reasoning','text']:['reasoning','text','tool-call']);
    for (const p of parts) {
        const expected={type:p.type};
        for(const k of carried) if(extras[k]!==undefined && (k==='providerMetadata'||p.type==='tool-call')) expected[k]=extras[k];
        assert.deepEqual(p,expected);
        assert.equal(JSON.stringify(p),JSON.stringify(expected));
    }
    const next=await read(reply.messages);
    assert.equal(next[0].content.length,parts.length);
    for(const [i,p] of parts.entries())for(const key of Object.keys(p))assert.deepEqual(next[0].content[i][key],p[key]);
    return normalized([events,reply,next]);
}
for(const kind of ['text','tool','mixed'])for(const mode of ['regular','undefined'])for(let mask=0;mask<64;mask++) {
    const [a,b]=await Promise.all(pair.map(api=>stream(api,mask,mode,kind)));
    compare(a,b);counters.recorded++;
}
for (const providerExecuted of [true,1,[],{},'yes'])for (const type of ['tool-input-start','tool-input-delta','tool-input-end','tool-call']) {
    const traces=pair.map(({NativeResponseCollector})=>{
        const c=new NativeResponseCollector('blocked');
        let reason;
        assert.throws(()=>c.push({type,id:'a',name:'lookup',input:{},providerExecuted}),e=>{
            reason=e; return e.code==='OPENCODE_MALFORMED_OUTPUT'&&e.message==='Provider-executed tools are unsupported by this model slot';
        });
        assert.throws(()=>c.finish(),e=>e===reason);
        return [reason.code,reason.message];
    });
    compare(...traces);counters.blocked++;
}
console.log(JSON.stringify({...counters,sha256:hash.digest('hex')}));
