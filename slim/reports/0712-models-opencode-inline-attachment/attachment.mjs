// Compare installed surfaces. Hook injection supplies synthetic native output,
// never filesystem or process capabilities. The separate wire probe reads a real fixture.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { Socket } from 'node:net';
import { registerHooks } from 'node:module';
import { realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
assert.equal(process.argv.length,3);
const root=pathToFileURL(realpathSync(process.argv[2]+'/share/opencode-runtime')+'/').href;
let io=0;
globalThis.fetch=Socket.prototype.connect=()=>{io++;throw Error('unexpected network');};
registerHooks({load(url,context,next){
    const x=next(url,context);
    if(url===root+'workflow/opencode-runtime/compaction.mjs'){
        return {...x,source:String(x.source)+'\nexport { canonicalToolResultBlock, canonicalToolResult };\n'};
    }
    if(url===root+'workflow/opencode-runtime/files.mjs'){
        const s=String(x.source);
        const token='        const blocks = ';
        assert.equal(s.split(token).length,2);
        // Inject the result at the private native boundary, not into the decoder.
        const m=s.match(/(const \{ result: native, synthetic \} = await )(withNativeFiles\([\s\S]*?\);)\n        const blocks = /);
        assert(m);
        const source=s.replace(m[0],m[1]+"(globalThis.__nativeFixture ?? "+m[2].slice(0,-1)+");\n        const blocks = ");
        return {...x,source};
    }
    return x;
}});
const [{ toNativeRequest },{ LanguageModel },{ nativeContext, canonicalToolResultBlock, canonicalToolResult },{ executeNativeFile }]=await Promise.all([
    import(root+'model/opencode-provider/messages.mjs'),
    import(root+'workflow/opencode-runtime/node_modules/@opencode/ai/dist/index.js'),
    import(root+'workflow/opencode-runtime/compaction.mjs'),
    import(root+'workflow/opencode-runtime/files.mjs'),
]);
const hash=createHash('sha256');
const counts={};
const outcome=(name,ok,data)=>{
    hash.update(JSON.stringify([name,ok,data])+'\n');
    const key=name+(ok?'-ok':'-error');
    counts[key]=(counts[key]??0)+1;
};
const noSignal=new AbortController().signal;
const model=LanguageModel.make({id:'model',provider:'provider',route:{}});
const modelRef={provider:'provider',model:'model'};
const call={id:'call', name:'read', args:{path:'fixture'}, surface:'function', raw_arguments:null};
const message=(id,role,payload)=>({id,role,parts:[{part_id:id+'-part',payload}],metadata:null});
const result=(blocks,ok)=>({call_id:call.id,ok,output:'lead',content:blocks,error:ok?null:'failed',metadata:null});
function history(value) {
    return [message('u','User',{Text:{text:'hi'}}),message('a','Assistant',{ToolCall:{call}}),message('t','Tool',{ToolResult:{result:value}})];
}
async function modelProjection(r, signal=noSignal) {
    const native=await toNativeRequest({model:modelRef,operation:'Complete',reasoning:{},response_format:'Text',tool_choice:'None',
        tools:[],instructions:[],messages:history(r),limits:{},sampling:{},cache:{}},model,{signal});
    const row=native.messages[2].content[0].result;
    return row.type==='error'?row.value.content:row.value;
}
async function contextProjection(r) {
    const ctx=await nativeContext({request:{model:modelRef}},history(r));
    assert.equal(ctx.messages[1].content[0].state.status,r.ok?'completed':'error');
    return ctx.messages[1].content[0].state.content;
}
const mimeTypes=['image/png','IMAGE/JPEG','image/','image/svg+xml','image/vnd.test+png','image/raw-data','image/with;semi','image/png\t',
    'image/png\n','image/λ','application/octet-stream','audio/wav','image','',null,7];
const payloads=['','eA==','eA==\n','eA==\r\neQ==','two,commas,✧','a;a','ÿ\u0000👀',null,42];
const format=(mime,data)=>'data:'+mime+';base64,'+data;
const lead={type:'text',text:'lead'};
const trailing={type:'text',text:'tail\né'};
const nativeFile=(mime,data)=>({type:'file',mime,uri:format(mime,data)});
const errorRecord=e=>[e.code??null,e.message];
for(const mime of mimeTypes)for(const data of payloads)for(const ok of [true,false]){
    const attachment={type:'image',mime_type:mime,data};
    const blocks=[attachment,trailing];
    const r=result(blocks,ok);
    try {
        const projected=await modelProjection(r);
        assert.deepEqual(projected,[lead,nativeFile(mime,data),trailing]);
        outcome('model',true,projected);
    }catch(e){
        if(e.name==='AssertionError')throw e;
        assert.equal(e.message,'Schema validation failed');
        assert.notEqual(typeof mime,'string');
        outcome('model',false,errorRecord(e));
    }
    try{
        const projected=await contextProjection(r);
        assert.equal(typeof mime,'string');
        assert.equal(typeof data,'string');
        assert(/^image\//i.test(mime));
        assert.deepEqual(projected,[lead,nativeFile(mime,data),trailing]);
        outcome('context',true,projected);
    }catch(e){
        if(e.name==='AssertionError')throw e;
        assert.equal(e.message,'Unsupported canonical OpenCode tool-result content; only text and inline images are bridged');
        assert(typeof mime!=='string' || !/^image\//i.test(mime) || typeof data!=='string');
        outcome('context',false,errorRecord(e));
    }
}
for(const item of [{type:'json',value:{a:0,b:['x',null]}},{type:'image',get mime_type(){return 'image/png';},data:'eA=='},
    {type:'binary',mime_type:'image/png',data:'Qw=='},{type:'text',text:''}]){
    for(const [name,fn] of [['model',modelProjection],['context',contextProjection]]){
        try{outcome(name+'-other',true,await fn(result([item],false)));}
        catch(e){outcome(name+'-other',false,errorRecord(e));}
    }
}
await assert.rejects(modelProjection(result([],true),AbortSignal.abort(new Error('before request'))),/before request/);
const mimeCases=['image/png','IMAGE/PNG','application/octet-stream','image/png;charset=ascii','', 'image/🖼',
    'image/','image/new\nline','image/type:sub'];
const variants=[
    (m,d)=>format(m,d), (m,d)=>'DATA:'+m+';base64,'+d, (m,d)=>' '+format(m,d),
    (m,d)=>'data:'+m+';BASE64,'+d,(m,d)=>'data:'+m+';base64;name=inline,'+d,
    (m,d)=>'data:'+m+','+d,
    (m,d)=>({toString(){return format(m,d);}}),
    ()=>null, ()=>undefined,()=>'https://127.0.0.1:1/never-accessed',()=>'/synthetic/no-file',
];
const input={cwd:'/synthetic/root',call};
const badCompaction='Unsupported native OpenCode tool-result attachment; expected an inline image';
for(const mime of mimeCases)for(const data of payloads.slice(0,6))for(const make of variants){
    const uri=make(mime,data);
    const expected=/^data:([^;]+);base64,(.*)$/s.exec(uri);
    for(const type of ['file','binary','text']){
        const file={type,mime,uri,text:'inline'};
        const compOk=type==='text'||(type==='file'&&expected&&expected[1]===mime&&/^image\//i.test(mime));
        if(compOk){
            let projected;
            try{projected=canonicalToolResultBlock(file);}catch(e){assert.fail('Allowed canonical file was refused: '+e.message);}
            assert.deepEqual(projected,type==='text'?{type:'text',text:'inline'}:{type:'image',mime_type:mime,data:expected[2]});
            outcome('restore',true,projected);
        }else{
            let error;
            assert.throws(()=>canonicalToolResultBlock(file),e=>{error=e;return e.message===badCompaction;});
            outcome('restore',false,errorRecord(error));
        }
        const native=[lead,file,trailing];
        globalThis.__nativeFixture={result:{content:native,output:'native-only',metadata:{fixture:1}},synthetic:[]};
        const result=await executeNativeFile(input,noSignal);
        if(type==='text'||expected){
            const files=type==='text'?[]:[{type:expected[1].startsWith('image/')?'image':'binary',mime_type:expected[1],data:expected[2]}];
            const text=type==='text'?'lead\ninline\ntail\né':'lead\ntail\né';
            assert.equal(result.ok,true);assert.deepEqual(result.content,files);assert.equal(result.output,text);
            assert.deepEqual(result.metadata,{'opencode/output':'native-only','opencode/metadata':{fixture:1},'opencode/synthetic':[]});
            outcome('file',true,result);
        }else{
            assert.equal(result.ok,false);
            assert.equal(result.error,'OpenCode returned an unsupported external file attachment');
            assert.deepEqual(result.content,[]);assert.equal(result.output,'');
            outcome('file',false,result);
        }
    }
    const mismatch={type:'file',mime:'image/different',uri};
    assert.throws(()=>canonicalToolResultBlock(mismatch),e=>e.message===badCompaction);
    outcome('mismatch',false,typeof uri);
}
for(const ok of [true,false])for(const order of [[lead,1,trailing],[1,lead,trailing],[trailing,1,lead],[1,1]]){
    const content=order.map(x=>x===1?nativeFile('image/png','eA=='):x);
    const row=canonicalToolResult({id:'call',result:ok?{type:'content',value:content}:{type:'error',value:{error:{message:'failed'},content}}}).ToolResult.result;
    const projected=content.map(item=>item.type==='file'?{type:'image',mime_type:'image/png',data:'eA=='}:item);
    assert.equal(row.output,projected[0].type==='text'?projected.shift().text:'');
    assert.deepEqual(row.content,projected);
    assert.equal(row.ok,ok);assert.equal(row.error,ok?null:'failed');
    outcome('restored-order',true,row);
}
assert.equal(io,0);
console.log(JSON.stringify({counts,sha256:hash.digest('hex')}));
