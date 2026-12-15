import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [oldPath,newPath]=process.argv.slice(2);
async function imports(prefix) {
    const use = p=>import(pathToFileURL(resolve(prefix,"share/pi-runtime",p)));
    const local=await use("components/pi-runtime-js/messages.mjs");
    const tools=await use("tool/pi-tools/adapter.mjs");
    const result=typeof local.piContent==="function"
      ? (r,mode)=>{
          const fields={content:local.piContent(r),details:r.metadata?.["pi/details"]};
          if(mode==="live") fields.structuredContent=r.metadata?.["pi/structured_content"] ?? undefined;
          return fields;
        }
      : (await use("components/pi-runtime-js/tool-result.mjs")).piResultFields;
    return { local, tools, result };
}
const before=await imports(oldPath);
const after=await imports(newPath);
const model={provider:"fixture",api:"fixture",id:"fixture"};
const us=['',null,undefined,false,0,{nested:[0,false]}];
const state=[true,false,0,undefined];
const content=[
  [],[{type:"text",text:"same"}],[{type:"json",value:{"empty":null,"text":"содержимое"}}],
  [{type:"json",value:undefined}],[{type:"unsupported"}],
  [{type:"image",data:"AA==",mime_type:"image/png"},{type:"text",text:"after image"}],
  [{type:"text",text:"before"},{type:"json",value:0},{type:"image",data:"AA==",mime_type:"image/png"}],
];
const nativeContent=[[],[{type:"text",text:"synth"}],[{type:"image",mimeType:"image/png",data:"AA=="}],
                     [{type:"text",text:"one"},{type:"image",data:"AA==",mimeType:"image/png"},{type:"text",text:"two"}],
                     [{type:"fixture-other"}],[]];
const makeMessage = result=>({role:"Tool",name:"fixture-read",parts:[{payload:{ToolResult:{result}}}]});
function observe(f) {
    try {return {ok:true,value:f()};}
    catch(e){return {ok:false,name:e.name,message:e.message};}
}
const trace=[], counts={history:0,live:0,producer:0,errors:0};
function compare(kind,a,b) {
    assert.deepStrictEqual(a,b);assert.equal(JSON.stringify(a),JSON.stringify(b));
    counts[kind]++;
    if(a.ok===false)counts.errors++;
    trace.push([kind,a]);
}
for(const ok of state) for(const output of ["","inline"]) for(const error of ["",null,"error-only"])
for(const blocks of content) for(const detail of us) for(const structured of [undefined,null,false,0,{a:"opaque"}]){
    const meta=detail===undefined && structured===undefined ? undefined : {"pi/details":detail,"pi/structured_content":structured,"pi/unrelated":"keep-out"};
    const row={call_id:"r",ok,output,error,content:blocks,metadata:meta};
    const h=[before,after].map(x=>observe(()=>x.local.piMessage(makeMessage(row),model,new Map())));
    const l=[before,after].map(x=>observe(()=>x.result(row,"live")));
    compare("history",...h);compare("live",...l);
    if(h[1].ok) {
        assert.equal(Object.hasOwn(h[1].value,"structuredContent"),false);
        assert.strictEqual(h[1].value.details,detail);
    }
    if(l[1].ok) {
        assert.equal(Object.hasOwn(l[1].value,"structuredContent"),true);
        assert.strictEqual(l[1].value.structuredContent,structured??undefined);
    }
}
for (const isError of [true,false,undefined,"truthy"]) for(const c of nativeContent)
for(const details of us) for(const structuredContent of us) for(const failure of [undefined,new Error("fixture")]) {
    const value={content:c,isError,details,structuredContent};
    compare("producer",...[before,after].map(x=>observe(()=>x.tools.toToolResult("call",value,failure))));
}
for(const mode of ["history","live"]) {
    const effects=[];
    for(const impl of [before,after]) {
        const getters=[];
        const result={call_id:"r",ok:true,output:"inline",error:null,content:[],
          get metadata(){getters.push("metadata");return {
            get ["pi/details"](){getters.push("details");return null;},
            get ["pi/structured_content"](){getters.push("structured");return false;},
          };}};
        effects.push(mode==="history"?observe(()=>impl.local.piMessage(makeMessage(result),model,new Map())):
            observe(()=>impl.result(result,"live")));
        effects.push(getters);
    }
    assert.deepEqual(effects.slice(0,2),effects.slice(2));
    assert.deepEqual(effects[1],mode==="history"?["metadata","details"]:["metadata","details","metadata","structured"]);
    trace.push(["access",mode,effects[1]]);
}
console.log(JSON.stringify(counts),createHash("sha256").update(JSON.stringify(trace)).digest("hex"));
