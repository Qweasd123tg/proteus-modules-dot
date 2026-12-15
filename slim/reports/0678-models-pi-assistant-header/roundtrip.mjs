// node roundtrip.mjs BEFORE AFTER — installed Pi modules, no SDK transport or account access.
import { strict as assert } from "node:assert";
import { createHash } from "node:crypto";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
const hash = createHash("sha256");
async function modules(prefix) {
    const at = file => import(pathToFileURL(resolve(prefix,"share/pi-runtime",file)));
    return { ...await at("model/pi-provider/response.mjs"), ...await at("components/pi-runtime-js/messages.mjs") };
}
assert.equal(process.argv.length, 4);
const [before, after] = await Promise.all(process.argv.slice(2).map(modules));
const model = { provider:"actual", api:"sdk", id:"from-binding" };
const reasons = ["stop","length","toolUse","aborted","error","future","ToolCalls","",null,undefined,0,1,true,
    ["stop"],["length"],["toolUse"],[],{},"constructor","valueOf","toString","__proto__"];
const finishes = ["Stop","Length","ToolCalls","Error","Unknown","ContentFilter","",null,undefined,0,1,true,
    ["Stop"],["Length"],["ToolCalls"],[],{},"constructor","valueOf","toString","__proto__"];
const turns = [true,false,null,undefined,0,1,"false"];
const block = [
    {type:"text",text:"old",textSignature:"sig"},
    {type:"thinking",thinking:"thought",thinkingSignature:"sig-2"},
    {type:"thinking",thinking:"hidden",thinkingSignature:"protected",redacted:true},
    {type:"toolCall",name:"read",id:"call-id",arguments:{path:"old"},thoughtSignature:"sig-3"},
];
const usage = {input:14,output:8,cacheRead:3,cacheWrite:2,totalTokens:27,reasoning:4};
let nativeRows=0, historyRows=0, overrides=0, odd=0;
const add = x => hash.update(JSON.stringify(x, (_,v) => typeof v === "function" ? "<fn:"+v.name+">" : v)+"\n");
function normalize(reply) {
    for (const [i,p] of reply.messages[0].parts.entries()) {
        assert.match(p.part_id, /^[0-9a-f-]{36}$/);
        p.part_id = "p"+i;
    }
    return reply;
}
for (const stopReason of reasons) for (const endTurn of turns) for(let mask=0;mask<16;mask++) {
    const content = block.filter((_,i)=>mask&(1<<i));
    const message = { role:"assistant",provider:"old-provider",api:"old-api",model:"old-model",timestamp:71,
        ...JSON.parse('{"__proto__":{"source":"fixture"}}'),responseId:"previous",usage,stopReason,content,
        ...(endTurn===undefined?{}:{endTurn}) };
    const left = normalize(before.canonicalAnswer(message,"m")), right = normalize(after.canonicalAnswer(message,"m"));
    assert.deepEqual(left, right);
    const {content:ignored, ...header} = message;
    assert.deepEqual(right.messages[0].metadata.pi_native.header, header);
    assert(!Object.hasOwn(right.messages[0].metadata.pi_native.header,"content"));
    assert.equal(right.finish_reason, ({stop:"Stop",length:"Length",toolUse:"ToolCalls"})[stopReason]);
    nativeRows++; add(right);
    for(const layout of ["compact","legacy","legacy-clash","bare"]) {
        const row = structuredClone(right.messages[0]);
        if(layout==="legacy" || layout==="legacy-clash") row.metadata.pi_native = structuredClone(message);
        if(layout==="legacy-clash") row.metadata.pi_native.header = { ...header, content:[{type:"text",text:"wrong"}] };
        if(layout==="bare") row.metadata=null;
        for(const {payload:p} of row.parts) {
            if(p.Text) p.Text.text = "new";
            if(p.ToolCall) p.ToolCall.call.args.path = "new";
        }
        const a=before.piMessages([row],model)[0], b=after.piMessages([row],model)[0];
        assert.deepEqual(a,b);
        if(mask&1)assert.equal(b.content[0].text,"new");
        if(mask&8)assert.equal(b.content.at(-1).arguments.path,"new");
        if(mask&4)assert.equal(b.content.find(item=>item.redacted).thinkingSignature,"protected");
        assert.equal(b.model,layout==="bare"?model.id:"old-model");
        historyRows++; add(b);
    }
}
for(const finish_reason of finishes) for (const end_turn of turns) {
    const request = {finish_reason,end_turn,messages:[]};
    const one=before.assistant(request,model),two=after.assistant(request,model);
    assert.deepEqual(one,two);
    assert.equal(two.stopReason, ({ Stop:"stop",Length:"length",ToolCalls:"toolUse" })[finish_reason]??"error");
    assert.equal(Object.hasOwn(two,"endTurn"),typeof end_turn==="boolean");
    const stream=after.finishedStream(two);
    for await (const event of stream) {
        assert.equal(event.message,two);
        assert.equal(event.reason,two.stopReason);
    }
    assert.equal(await stream.result(),two);
    overrides++;add(two);
}
// Malformed content still fails on the same side before evaluating a late stop.
for (const fixture of [null,{}, {content:null},{content:[{type:"other"}]},{content:[],usage:null},
    {content:[null]}, {content:[{type:"thinking",redacted:true,thinking:"protected"}],usage:null}]) {
    function outcome(api) {
        try { api.canonicalAnswer(fixture,"invalid"); }
        catch (e) { return [e.name,e.message]; }
        throw Error("unexpected success");
    }
    assert.deepEqual(outcome(before),outcome(after)); odd++;add(outcome(after));
}
console.log(JSON.stringify({nativeRows,historyRows,overrides,odd,sha256:hash.digest("hex")}));
