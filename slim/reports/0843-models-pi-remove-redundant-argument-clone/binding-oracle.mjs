import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
import { deepStrictEqual, notStrictEqual, strictEqual } from "node:assert";

const [tag,before,after] = process.argv.slice(2);
const imp = (side,path) => import(pathToFileURL(resolve(side,"share/pi-runtime",path)).href);
const sdkPath = "tool/pi-tools/node_modules/@earendil-works/pi-coding-agent/dist/core/tools/index.js";
const { createCodingToolDefinitions } = await imp(before,sdkPath);
const nativeOld=(await imp(before,"workflow/pi-runtime/tool-arguments.mjs")).executionCall;
const nativeNew=(await imp(after,"workflow/pi-runtime/tool-arguments.mjs")).executionCall;
const tools=new Map(createCodingToolDefinitions("/tmp").map(t=>[t.name,t]));
const clone=globalThis.structuredClone;
let observe=false, count=0;
globalThis.structuredClone=(...args)=>{
    if(observe) count++;
    return clone(...args);
};
const digest=createHash("sha256");
let ok=0, invalid=0, identity=0, prior=0, revised=0, copiesAvoided=0, tests=0;
const nested = {
    name:"fixture-nested",
    parameters:{type:"object",properties:{
        shape:{type:"array",items:{type:"object",properties:{depth:{type:"integer"},label:{type:"string"}},required:["depth","label"]}},
        keep:{type:"boolean"}
    },required:["shape","keep"]}
};
const mutatingPrep = { ...nested, name:"fixture-preparer", prepareArguments(input) {
    input.shape[0].depth = "8";
    input.keep = true;
    return input;
} };
const failingPrep = { ...nested,name:"fixture-failure",prepareArguments(input) {
    input.shape[0].label="never retained";
    throw Error("fixture preparer refusal");
} };

function trial(f, tool, sample, optimized) {
    const call=clone(sample), raw=JSON.stringify(call);
    count=0;observe=true;
    let result;
    try { result=f(call,tool); } finally { observe=false; }
    strictEqual(JSON.stringify(call),raw);
    const output=clone(result);
    if(result!==call && result.args && typeof result.args==="object") {
        notStrictEqual(result.args,call.args);
        // A later host/tool cannot mutate saved sampled arguments through this binding.
        if(result.args.shape?.length) result.args.shape[0].label="changed after checkpoint";
        else if(result.args.edits?.length) result.args.edits[0].newText="changed after checkpoint";
        else result.args.bindingProbe="changed after checkpoint";
        strictEqual(JSON.stringify(call),raw);
    }
    return { output, clones:count, reused:result===call };
}
function compare(tool, name,args) {
    const call={id:"fixture-"+tests,name,args,raw_arguments:JSON.stringify(args),surface:"function",
        metadata:{test:"fixture only"}};
    const a=trial(nativeOld,tool,call,false), b=trial(nativeNew,tool,call,true);
    deepStrictEqual(a.output,b.output);
    strictEqual(a.reused,b.reused);
    if(tool && !tool.prepareArguments) {
        strictEqual(b.clones+1,a.clones);
        copiesAvoided++;
    } else strictEqual(b.clones,a.clones);
    if(!tool) identity++;
    else if(a.reused) invalid++;
    else ok++;
    prior+=a.clones;revised+=b.clones;tests++;
    digest.update(JSON.stringify([a.output,a.reused])+"\n");
}
const read=tools.get("read"), edit=tools.get("edit"), write=tools.get("write"), bash=tools.get("bash");
for(let i=0;i<512;i++){
    compare(read,"read",i%5===0?{offset:i}:{path:"local-only",offset:i%2?String(i):i,limit:i%3?null:"3"});
    compare(write,"write",i%11===0?{path:"local-only"}:{path:"local-only",content:"fixture "+"π".repeat(i%80)});
    compare(bash,"bash",i%7===0?{timeout:i}:{command:"echo validation only",timeout:i%2?String(i):i});
    compare(edit,"edit",i%3===0?{path:"local-only",edits:'[{"oldText":"before","newText":"after"}]'}:
        i%3===1?{path:"local-only",oldText:"before",newText:"after"}:{path:"local-only",edits:"not-json"});
    if(i%2===0) {
        const args={shape:[{depth:String(i),label:"original"},{depth:2,label:"context"}],keep:false};
        compare(nested,nested.name,args);
        compare(mutatingPrep,mutatingPrep.name,args);
        compare(failingPrep,failingPrep.name,args);
    }
    if(i%4===0) compare(undefined,"fixture-missing",{path:"local-only"});
}
strictEqual(tests,2944);strictEqual(identity,128);strictEqual(copiesAvoided,1792);
console.log(tag,tests,ok,invalid,identity,prior,revised,copiesAvoided,digest.digest("hex"));
