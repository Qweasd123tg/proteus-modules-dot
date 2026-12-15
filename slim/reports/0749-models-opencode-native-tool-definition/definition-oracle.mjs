import assert from "node:assert/strict";
import { Socket } from "node:net";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [left, right] = process.argv.slice(2);
globalThis.fetch = Socket.prototype.connect = () => { throw Error("unexpected network"); };
const load = (tag, relative) => import(pathToFileURL(resolve(tag,relative)).href);
async function side(tag) {
    const { toNativeRequest } = await load(tag,'model/opencode-provider/messages.mjs');
    const { nativeContext } = await load(tag,'workflow/opencode-runtime/compaction.mjs');
    const { LanguageModel } = await load(tag,'workflow/opencode-runtime/node_modules/@opencode/ai/dist/index.js');
    const model=LanguageModel.make({ id:"fixture", provider:"local", route:{id:"fixture",providerMetadataKey:"local"} });
    return { toNativeRequest, nativeContext, model };
}
const [baseline, candidate] = await Promise.all([side(left),side(right)]);
let cases=0;
const hash=createHash("sha256");
async function outcome(action) {
    try { return { result:await action() }; } catch(error) {
        return { name:error.name, message:error.message, code:error.code };
    }
}
async function compare(label,run) {
    const a=await outcome(()=>run(baseline));
    const b=await outcome(()=>run(candidate));
    const sn=JSON.stringify(a);
    assert.deepStrictEqual(b,a,label);
    assert.equal(JSON.stringify(b),sn,label);
    hash.update(label+":"+sn+"\n");
    cases++;
    return b;
}
const request=tools=>({
    model:{provider:"openai",model:"gpt-fixture"},response_format:"Text",tool_choice:"Auto",operation:"Complete",
    instructions:[{text:"fixture instructions"}],tools,messages:[],sampling:{},limits:{},cache:{},
    client_metadata:{session_id:"fixture-id"},
});
const model=(s,tools,options)=>s.toNativeRequest(request(tools),s.model,options);
const compaction=(s,tools)=>s.nativeContext({request:request(tools)},[]);
const baseSchema={type:"object",properties:{q:{type:"string"}},required:["q"],additionalProperties:false};
const outSchema={type:"object",properties:{ok:{type:"boolean"}}};
const kinds=[undefined,null,"function","workflow_function","other","",false,0];
const outputs=[undefined,null,0,"",false,{},outSchema];
const names=["find","проверка","a.b",""];
const descriptions=["Read toy data","",{ localized:"description" },undefined];
const spec=(name,description,input_schema,surface)=>{
    const result={name,description,input_schema};
    if(surface!==undefined)result.surface=surface;
    return result;
};
for (const kind of kinds) for (const output_schema of outputs) for (const [index,name] of names.entries()) {
    const tool=spec(name,descriptions[index],index%2?{}:baseSchema,{kind,output_schema});
    await compare("model DTO "+String(kind)+" "+String(output_schema)+" "+name,s=>model(s,[tool]));
    // Independent compaction does not admit, execute, or retain the optional model output schema.
    await compare("compaction DTO "+String(kind)+" "+String(output_schema)+" "+name,s=>compaction(s,[tool]));
}
for(const tool of [null,undefined,{},spec("a","b",baseSchema,null),spec("a","b",baseSchema,false),
                       spec("a",null,undefined,undefined),Object.create(null) ]){
    await compare("model partial definition",s=>model(s,[tool]));
    await compare("compaction partial definition",s=>compaction(s,[tool]));
}
for(const tools of [[],null,undefined,{},false]){
    await compare("model collection boundary",s=>model(s,tools));
    await compare("compact collection boundary",s=>compaction(s,tools));
}
for(const [kind,accepted] of [["function",true],["workflow_function",true],["other",false]]){
    const tool=spec("lookup","offline",baseSchema,{kind,output_schema:outSchema});
    const out=await compare("model route witness "+kind,s=>model(s,[tool],{modelInfo:{providerID:"opencode-go"}}));
    if(accepted){
        assert.deepEqual(out.result.tools.map(def=>({...def})),[{type:"tool",name:"lookup",description:"offline",inputSchema:baseSchema,outputSchema:outSchema}]);
        assert.equal(out.result.http.headers["x-opencode-session-id"],"fixture-id");
        assert.deepEqual(Object.keys(out.result.tools[0]),["type","name","description","inputSchema","outputSchema"]);
    }else assert.deepEqual(out,{name:"Error",message:"Unsupported native tool surface: other",code:"OPENCODE_UNSUPPORTED_REQUEST"});
    const local=await compare("compaction route witness "+kind,s=>compaction(s,[tool]));
    assert.deepEqual(local.result.tools.definitions,[{type:"tool",name:"lookup",description:"offline",inputSchema:baseSchema}]);
    assert.deepEqual(Object.keys(local.result.tools.definitions[0]),["type","name","description","inputSchema"]);
}
for(const branch of ["model","compaction"]) for(const mode of ["normal","cancel","unsupported-kind","bad-schema","bad-output","bad-name"]){
    const r=await compare("read order "+branch+" "+mode,async s=>{
        const trace=[];
        const get=(key,value)=>{
            trace.push(key);
            if ({ "bad-schema":"input_schema","bad-output":"output_schema","bad-name":"name" }[mode]===key)
                throw Error("fixture property error "+key);
            return value;
        };
        const surface={
            get kind(){return get("kind",mode==="unsupported-kind"?"other":"function")},
            get output_schema(){return get("output_schema",outSchema)},
        };
        const counter={
            get name(){return get("name","read")},
            get description(){return get("description","text")},
            get input_schema(){return get("input_schema",baseSchema)},
            get surface(){return get("surface",surface)},
        };
        const ctrl=new AbortController();
        if(mode==="cancel")ctrl.abort(Error("fixture cancellation"));
        const got=await outcome(()=>branch==="model"?model(s,[counter],{signal:ctrl.signal}):compaction(s,[counter]));
        return {trace,got};
    });
    if (mode==="normal"&&branch==="model")
        assert.deepEqual(r.result.trace,["surface","kind","name","description","input_schema","surface","output_schema","surface","output_schema"]);
    if (mode==="normal"&&branch==="compaction")
        assert.deepEqual(r.result.trace,["name","description","input_schema"]);
    if (mode==="cancel"&&branch==="model")
        assert.deepEqual(r.result.trace,[]);
}
const order=[spec("one","a",baseSchema),spec("two","b",baseSchema,{kind:"workflow_function",output_schema:outSchema})];
for(const format of [model,compaction]){
    const got=await compare("ordered tool list",s=>format(s,order));
    const rows=Array.isArray(got.result.tools)?got.result.tools:got.result.tools.definitions;
    assert.deepEqual(rows.map(tool=>tool.name),["one","two"]);
}
console.log(left,right,cases,hash.digest("hex"));
