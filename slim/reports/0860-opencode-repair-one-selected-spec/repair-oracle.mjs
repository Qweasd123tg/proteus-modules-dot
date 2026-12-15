import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
const load = p => import(pathToFileURL(resolve(p, "share/opencode-runtime/workflow/opencode-runtime/repair.mjs")));
const [A,B] = await Promise.all(process.argv.slice(2).map(load));
const digest = createHash("sha256");
const run = async (mod, input, specs, signal = new AbortController().signal) => {
    try { return { output: await mod.repairNativeCall(input, specs, signal) }; }
    catch (error) { return { error: [error.name,error.message] }; }
};
const pair = async (input, specs, signal, expected) => {
    const before = JSON.stringify([input,specs]);
    const a = await run(A,input,specs,signal),b = await run(B,input,specs,signal);
    assert.deepEqual(a,b);
    if (expected) assert.deepEqual(a.output?.args,expected);
    assert.equal(JSON.stringify([input,specs]),before);
    digest.update(JSON.stringify(a));
    return a;
};
const base = {
    name: "probe", description: "typed probe",
    input_schema: {type:"object",properties: {
        mode:{type:"string"}, number:{type:"integer"}, optional:{type:"string"},
        list:{type:"array",items:{type:"boolean"}},
        nested:{$ref:"#/$defs/node"},
    }, additionalProperties:false,$defs:{node:{type:"object",properties:{flag:{type:"boolean"}}}}},
};
const duplicate = {
    ...base, description: "same ID with a different schema",
    input_schema:{type:"object",properties:{number:{type:"string"}},additionalProperties:true},
};
const fallback = [{name:"other",description:"Different ID",input_schema:{type:"object",properties:{number:{type:"number"}}}}];
const call = (id,name,args,raw_arguments=null) => ({id,name,args,surface:"function",raw_arguments});
for (let i=0;i<256;i++) {
    const args={ mode:"μ_"+i,number:String(i),optional:null,list:["true","false"],nested:{flag:"true"},extra:1 };
    const reduced={mode:args.mode,number:i,list:[true,false],nested:{flag:true}};
    const execute={...base,name:"execute"};
    await pair(call(i,"probe",args),[...fallback,base,duplicate],undefined,reduced);
    await pair(call(i,"probe",args),[duplicate,...fallback,base],undefined,args);
    await pair(call(i,"probe",{},JSON.stringify(args)),[base],undefined,reduced);
    await pair(call(i,"probe",args,"null"),[base]);
    await pair(call(i,"Probe",args),[base],undefined,args);
    await pair(call(i,"execute",args),[execute,base],undefined,args);
    await pair(call(i,"probe",args),[{...base,input_schema:{type:"string"}}],undefined,args);
    await pair(call(i,"probe",args),[],undefined,args);
}
for (const raw of ["{","{ // invalid", "undefined", "[1,]"]) {
    const out=await pair(call(raw,"probe",{number:"8"},raw),[base]);
    assert.equal(out.error[0],"SyntaxError");
}
const cancelOutcomes=[];
const ctl=new AbortController();ctl.abort(new Error("fixture cancel marker"));
for (const [name,specs] of [["probe",[base]],["execute",[base]],["unknown",[base]]]) {
    const out=await pair(call(name,name,{number:"8"}),specs,ctl.signal);
    if (out.error) assert.match(out.error[1],/abort|cancel|interrupt/i);
    else assert.equal(out.output.name,name);
    cancelOutcomes.push(out.error?.[0] ?? "completed");
}
console.log(JSON.stringify({pairs:2055,parseErrors:4,cancelOutcomes,sha256:digest.digest("hex")}));
