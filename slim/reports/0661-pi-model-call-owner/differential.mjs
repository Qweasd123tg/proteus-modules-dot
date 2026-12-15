// Compare installed projector semantics without starting a network or reading user data.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
const load = prefix => import(pathToFileURL(resolve(prefix, "share/pi-runtime/components/pi-runtime-js/messages.mjs")));
const [before,after] = await Promise.all(process.argv.slice(2).map(load));
const model = { id: "sample", provider: "fake", api: "dummy" };
const digest = createHash("sha256");
const stats = { histories: 0, modelErrors: 0, workflowErrors: 0, differentModes: 0 };
const ref = () => {
    // The original adapter's row pre-index + row-local binding (no actual file reads).
    const names = new Map(), local = new Map();
    return (message, image) => {
        for (const p of message.parts) if (p.payload.ToolCall) names.set(p.payload.ToolCall.call.id,p.payload.ToolCall.call.name);
        const row = before.piMessage(message,model,local,image);
        if (local.size) local.clear();
        if (row.role === "toolResult") row.toolName = names.get(row.toolCallId) ?? row.toolName;
        return row;
    };
};
function capture(fn) {
    try { return { ok: fn() }; } catch(e) { return { error: [e.name,e.message] }; }
}
function project(messages, convert) {
    const seen = [];
    return capture(() => ({ rows: messages.map(m => convert(m, (block,path) => seen.push([block,path]))), seen }));
}
function compare(rows) {
    const bytes = JSON.stringify(rows);
    const l = project(rows,ref()), r = project(rows,after.piModelProjector(model));
    assert.deepStrictEqual(l,r,bytes);
    const initial = capture(() => before.piMessages(rows,model)), final = capture(() => after.piMessages(rows,model));
    assert.deepStrictEqual(initial,final,bytes);
    assert.equal(bytes,JSON.stringify(rows));
    const legacy = JSON.stringify([l,initial]);
    assert.equal(legacy,JSON.stringify([r,final]));
    digest.update(legacy+"\n");
    stats.histories++;
    if (l.error) stats.modelErrors++;
    if (initial.error) stats.workflowErrors++;
    if (!l.error && !initial.error && JSON.stringify(l.ok.rows)!==JSON.stringify(initial.ok)) stats.differentModes++;
}
const call = (name,id="x") => ({ToolCall:{call:{id,name,args:{z:1}}}});
const done = (id="x") => ({ToolResult:{result:{call_id:id,ok:true,content:[],output:"result"}}});
const row = (payloads,role="Tool",metadata={}) => ({role,metadata,name:"default",parts:payloads.map(payload=>({payload}))});
const atoms = [call("a"),call("b"),call("other","y"),call(null),call(""),done(),done("y"),
    {Text:{text:"t"}},{Opaque:{format:"skip"}},{Reasoning:{text:"x"}},{Image:{image:{path:"image",mime_type:"image/png"}}}];
const seed = row([call("earlier")],"Assistant");
const tail = row([done()]);
for (const a of atoms) for (const b of atoms) for (const c of atoms) for (const d of atoms) {
    compare([seed,row([a,b,c,d],"Assistant"),tail]);
    compare([row([a,b]),row([c,d]),tail]);
}
for (const bad of [null,{}, {Text:{text:"mixed"},...call("alias")},{ToolCall:{call:null}}, {ToolResult:{}},
    {Opaque:{format:"pi/thinking",data:{type:"thinking",thinking:"",redacted:true}}},
    {FileRef:{}}, {FileRef:{content:"ok"}}, {Unknown:1}, {ToolCall:false}, call("zero",0),done(0)]) {
    for (const atom of atoms) for (const role of ["Assistant","Tool","User","Developer","Unknown"]) {
        for (const native of [null,{header:{role:"toolResult",toolCallId:"x",toolName:"header"},parts:[{type:"toolCall",name:"wrong"}]},
            {role:"toolResult",toolCallId:"x",toolName:"legacy",content:[{type:"text",text:"wrong"}]}]) {
            for (const parts of [[atom,bad,done()],[atom,done(),bad],[bad,atom,done()]]) {
                compare([seed,row(parts,role,{pi_native:native}),tail]);
            }
        }
    }
}
console.log(JSON.stringify({...stats,sha256:digest.digest("hex")}));
