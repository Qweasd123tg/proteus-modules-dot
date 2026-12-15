import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { Socket } from "node:net";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [left, right] = process.argv.slice(2);
globalThis.fetch = Socket.prototype.connect = () => { throw Error("unexpected network"); };
const instrumentation = registerHooks({ load(url,context,next) {
    const loaded=next(url,context);
    if (!url.endsWith('/workflow/opencode-runtime/compaction.mjs')) return loaded;
    return { ...loaded, source: Buffer.from(loaded.source).toString()+"\nexport { canonicalPrompt };\n" };
} });
const load = (tag, relative) => import(pathToFileURL(resolve(tag,relative)).href);
async function side(tag) {
    const { toNativeRequest } = await load(tag,'model/opencode-provider/messages.mjs');
    const { canonicalPrompt, nativeContext } = await load(tag,'workflow/opencode-runtime/compaction.mjs');
    const { LanguageModel } = await load(tag,'workflow/opencode-runtime/node_modules/@opencode/ai/dist/index.js');
    const model=LanguageModel.make({ id:"fixture", provider:"local", route:{id:"fixture",providerMetadataKey:"local"} });
    return { toNativeRequest, canonicalPrompt, nativeContext, model };
}
const [baseline, candidate] = await Promise.all([side(left),side(right)]);
instrumentation.deregister();
let cases=0;
const hash=createHash("sha256");
const ids=/\b[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/g;
function normalize(value) {
    const cache=new Map();
    return JSON.stringify(value,(k,v)=>typeof v==="function" ? '<fn:'+v.name+'>' : typeof v==="symbol" ? '<symbol:'+String(v)+'>' : v)
        .replace(ids,id=>cache.get(id)??cache.set(id,"<uuid"+cache.size+">").get(id));
}
async function outcome(action) {
    try { return { result:await action() }; } catch(error) {
        return { name:error.name, message:error.message, code:error.code };
    }
}
async function compare(label,run) {
    const a=await outcome(()=>run(baseline));
    const b=await outcome(()=>run(candidate));
    const sn=normalize(a);
    assert.equal(normalize(b),sn,label);
    hash.update(label+":"+sn+"\n");
    cases++;
    return b;
}
const text={Text:{text:"строка λ🙂"}};
const toolCall={id:"call-1",name:"fixture",surface:"function",args:{q:"λ"}};
const toolResult={ToolResult:{result:{call_id:"call-1",ok:true,output:"toy result",content:[],error:null}}};
const roles=["User","Assistant","Tool","System","Developer","user","assistant","tool","system","missing","",
    "constructor","toString","__proto__","hasOwnProperty",undefined,null,42,0,true,false,[],["System"],[["system"]],
    {},{ role:"System" },new String("System"),Symbol("fixture")];
function request(rows) { return {
    response_format:"Text",tool_choice:"Auto",operation:"Complete",client_metadata:{session_id:"fixture-session"},
    messages:rows,instructions:[{text:"base instructions"}],tools:[],limits:{},sampling:{},cache:{},
};}
const part=payload=>({payload});
function row(role,parts,id="fixture-message"){
    return {id,role,parts,name:"fixture",metadata:null};
}
const routes=[
    [part(text)],
    [part({ToolCall:{call:toolCall}})],
    [part(toolResult)],
    [part({Reasoning:{text:"think",signature:"signature"}})],
    [],
    [part({Unknown:"error"})],
    null,
];
for (const role of roles) for (const [i,parts] of routes.entries()) {
    await compare('model '+String(role)+'/'+i,s=>
        s.toNativeRequest(request([row(role,parts)]),s.model,{modelInfo:{providerID:"opencode-go"}}));
}
for (const c of ["User","Assistant","Tool","System","Developer"]) {
    const projected=await compare("witness model role "+c,s=>s.toNativeRequest(request([
        row(c,c==="Tool"?[part(toolResult)]:[part(text)])]),s.model));
    assert.equal(projected.result.messages[0].role,
        c==="Developer"?"system":c.toLowerCase());
    assert.equal(projected.result.messages[0].id,"fixture-message");
}
for (const native of ["user","assistant","tool","system","developer", ...roles]) {
    for (const content of [
        [],[{type:"text",text:"answer"}],[{type:"reasoning",text:"analysis"},{type:"text",text:"answer"}],
        [{type:"tool-call",id:"call-1",name:"fixture",input:{q:1}}],
        [{type:"tool-result",id:"call-1",result:{type:"content",value:[{type:"text",text:"toy"}]}}],
        [{type:"unknown",text:"denied"}],
    ]) await compare("compact "+String(native)+"/"+JSON.stringify(content),s=>
        s.canonicalPrompt({role:native,content}));
}
for (const [native,canonical] of [["system","System"],["user","User"],["assistant","Assistant"],["tool","Tool"]]) {
    const observed=await compare("witness canonical role "+native,s=>
        s.canonicalPrompt({role:native,content:[{type:"text",text:"unchanged"}]}));
    assert.equal(observed.result.role,canonical);
    assert.equal(observed.result.parts[0].payload.Text.text,"unchanged");
}
// Parsed invalid DTOs and unusual local accessors retain failure precedence.
for (const mode of ["modelParts","modelRole","promptParts","promptRole","cancelled"]) {
    const out=await compare("getter trace "+mode,async s=>{
        const accesses=[];
        const fail=()=>{ throw Error("fixture role getter"); };
        const message={get role(){accesses.push("role");return fail();},name:"fixture",
            get parts(){accesses.push("parts");return mode==="modelParts"?null:[part(text)];},
            get content(){accesses.push("content");return [{type:mode==="promptParts"?"bad":"text",text:"ok"}];}};
        const ctrl=new AbortController();
        if (mode==="cancelled") ctrl.abort(new Error("fixture user cancellation"));
        const got=await outcome(() => mode.startsWith("prompt")
            ? s.canonicalPrompt(message)
            : s.toNativeRequest(request([message]),s.model,{signal:ctrl.signal}));
        return { accesses,got };
    });
    assert.deepEqual(out.result.accesses,({
        modelParts:["parts"],modelRole:["parts","role"],promptParts:["content"],promptRole:["content","role"],cancelled:[],
    })[mode]);
    if(mode==="cancelled")assert.match(out.result.got.message,/fixture user cancellation/);
}
const toolRoute=await compare("go stable binding and role order",s=>s.toNativeRequest(request([
    row("System",[part(text)],"sys"),row("Developer",[part(text)],"dev"),row("User",[part(text)],"u"),
    row("Assistant",[part({ToolCall:{call:toolCall}})],"a"),row("Tool",[part(toolResult)],"t"),
]),s.model,{modelInfo:{providerID:"opencode-go"}}));
assert.deepEqual(toolRoute.result.messages.map(m=>m.role),["system","system","user","assistant","tool"]);
assert.equal(toolRoute.result.http.headers["x-opencode-session-id"],"fixture-session");
const strict=await compare("durable compaction stays a separate strict history phase",s=>s.nativeContext({
    request:{ model:{provider:"openai",model:"gpt-fixture"},instructions:[] }, token_estimate:12,
},[
    row("System",[part(text)],"sys"),row("Developer",[part(text)],"dev"),row("User",[part(text)],"u"),
    row("Assistant",[part({ToolCall:{call:toolCall}})],"a"),row("Tool",[part(toolResult)],"t"),
]));
assert.deepEqual(strict.result.messages.map(m=>m.type),["system","system","user","assistant","assistant"]);
assert.equal(strict.result.messages[3].content[0].state.content[0].text,"toy result");
console.log(left,right,cases,hash.digest("hex"));
