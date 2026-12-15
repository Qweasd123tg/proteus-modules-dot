/** Private projection witness; deterministic IDs reveal any changed call order. */
import { registerHooks } from "node:module";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { deepStrictEqual, strictEqual } from "node:assert";

let flow;
globalThis.__arch175UUID = () => {
    const id = "00000000-0000-4000-8000-" + String(++flow.ids).padStart(12,"0");
    flow.sequence.push("id:" + id);
    return id;
};
globalThis.__arch175Sentinel = provenance => {
    if (provenance === "runtime") flow.single++;
};
registerHooks({load(url, ctx, next) {
    const result = next(url,ctx);
    const prompt = url.endsWith("/workflow/opencode-runtime/compaction.mjs");
    if (!prompt && !url.endsWith("/components/module-runtime-js/canonical.mjs"))
        return result;
    const source = Buffer.from(result.source).toString();
    const marker = 'import { randomUUID } from "node:crypto";';
    strictEqual(source.split(marker).length,2);
    const old = 'export function canonical(role, payload, provenance, binding) {';
    if (!prompt) strictEqual(source.split(old).length,2);
    return {...result, source:source.replace(marker,'const randomUUID = globalThis.__arch175UUID;')
        .replace(old,old+'\n    globalThis.__arch175Sentinel(provenance);')
        + (prompt ? '\nexport { canonicalPrompt };\n' : '')};
}});
const [tag,before,after] = process.argv.slice(2);
const installed = side => resolve(side,"share/opencode-runtime");
const pathOf = (side,sub) => pathToFileURL(resolve(installed(side),sub)).href;
const imports = await Promise.all([before,after].map(async side => ({
    ...(await import(pathOf(side,"workflow/opencode-runtime/compaction.mjs"))),
    ...(await import(pathOf(side,"components/module-runtime-js/canonical.mjs"))),
})));
const [left,right] = imports;
const text = {type:"text", text:"hé π 🚀"};
const image = {type:"file", mime:"image/png", uri:"data:image/png;base64,AAEC"};
const sample = [
    text, {type:"reasoning",text:"   opaque Unicode π"},
    {type:"tool-call",id:"lookup-one",name:"read",input:{path:"local-fixture",flags:[0,false,null]}},
    {type:"tool-result",id:"lookup-one",result:{type:"content",value:[text,image,text]}},
    {type:"tool-result",id:"no-output",result:{type:"error",value:{error:{message:"specimen"},content:[image,text]}}},
    {type:"tool-result",id:"error-empty",result:{type:"error",value:"ordinary failure"}},
    {type:"media",media:{data:"AAEC",mediaType:"image/png"}},
    {type:"media",media:{source:{name:"no inline data"}}},
    {type:"unsupported-context-fixture"},
];
const known = ["user","assistant","tool","system","unrecognized"];
const digest = createHash("sha256");
let total=0, fails=0, succeeds=0, parts=0, empty=0, sparse=0, firstTool=0, lateTool=0, direct=0;
function run(fn,input) {
    flow={ids:0,single:0,sequence:[]};
    try { flow.data = fn(input()); }
    catch (error) { flow.error = {name:error.name,message:error.message,code:error.code}; }
    const {single,...frame}=flow;
    return {single,frame};
}
function compare(project, lhs, rhs, input) {
    const a=run(lhs,input), b=run(rhs,input);
    deepStrictEqual(a.frame,b.frame);
    total++;
    digest.update(JSON.stringify(a.frame)+"\n");
    if (!project) { direct++; return; }
    if (a.frame.error) {
        strictEqual(a.frame.ids,0);
        strictEqual(a.single,0);
        strictEqual(b.single,0);
        fails++;
        return;
    }
    succeeds++;
    strictEqual(a.single,1);
    strictEqual(b.single,0);
    const row=a.frame.data;
    const ownParts=row.parts.filter(Boolean);
    parts+=ownParts.length;
    strictEqual(a.frame.ids,ownParts.length + (row.parts[0] ? 1 : 2));
    strictEqual(row.id,"00000000-0000-4000-8000-000000000001");
    strictEqual(row.phase,null);
    for (const p of ownParts) {
        strictEqual(p.provenance,"runtime");
        strictEqual(p.scope,"conversation");
    }
    if (row.parts.length===0) empty++;
    if (row.parts.length!==ownParts.length) sparse++;
    if (row.parts[0]?.payload.ToolResult) {
        firstTool++;
        strictEqual(row.tool_call_id,row.parts[0].payload.ToolResult.result.call_id);
    } else {
        if (ownParts.some(x=>x.payload.ToolResult)) lateTool++;
        strictEqual(row.tool_call_id,null);
    }
}
const scan = () => {
    for(let n=0; n<4096; n++){
        const len=n%7;
        const parts=new Array(len);
        let seed=(n*1664525+1013904223)>>>0;
        for(let j=0;j<len;j++){
            seed=(seed*1664525+1013904223)>>>0;
            if(seed%13===0) continue;
            parts[j]=sample[(seed>>>8)%sample.length];
        }
        compare(true,left.canonicalPrompt,right.canonicalPrompt,
            ()=>({role:known[n%known.length],content:parts}));
    }
};
scan();
for(const first of sample) {
    compare(true,left.canonicalPrompt,right.canonicalPrompt,()=>({
        get role(){ flow.sequence.push("role"); return "tool"; },
        content:[
            {get type(){flow.sequence.push("first");return first.type;},
             text:first.text,id:first.id, name:first.name, input:first.input,result:first.result, media:first.media},
            {get type(){flow.sequence.push("second");return "text";},text:"second"},
        ],
    }));
}
for(const role of ["User","Tool","Assistant","System"]) {
    for(const provenance of ["tool","runtime","user","compactor"]) {
        for(const payload of [{Text:{text:"content"}}, {ToolResult:{result:{call_id:"id"}}}]) {
            for(const binding of [undefined,{message_id:"bound-row",part_id:"bound-part"},{part_id:"pre-bound-part"}])
                compare(false, args => left.canonical(...args), args => right.canonical(...args),
                    ()=>[role,payload,provenance,binding]);
        }
    }
}
console.log(tag,total,succeeds,fails,empty,sparse,firstTool,lateTool,direct,parts,digest.digest("hex"));
