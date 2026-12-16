import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { createInterface } from "node:readline";

const workflow = "workflow/opencode-runtime/workflow.mjs";
const local = [
    workflow, "workflow/opencode-runtime/worker.mjs",
    "workflow/opencode-runtime/projection-id.mjs", "workflow/opencode-runtime/native-identity.mjs",
    "workflow/opencode-runtime/manifest.mjs", "workflow/opencode-runtime/dispatch.mjs",
    "components/model-runtime-js/opencode/finish.mjs",
    "components/module-runtime-js/component.mjs", "components/module-runtime-js/workflow-history.mjs",
    "components/module-runtime-js/workflow-events.mjs", "components/module-runtime-js/canonical.mjs",
    "components/module-runtime-js/model-stream.mjs",
];

const stubs = {
  "effect": "export const Effect = {\n  provideService: (key, value) => ({key,value}),\n  runPromise: (invoke, {signal}) => (signal.throwIfAborted(), invoke()),\n  tryPromise: () => { throw Error(\"fixture must not execute a tool\"); },\n  succeed: value => value, void: undefined,\n};\nexport const Stream = {fromIterable: rows => rows};",
  "@opencode/ai": "export const LLMClient = {Service:\"llm\"};",
  "@opencode/core/session/runner/step": "export const make = {pipe(...inputs) {\n  const layers = Object.fromEntries(inputs.map(({key,value}) => [key,value]));\n  return () => ({ attempt: () => () => {\n    const events = layers.llm.stream();\n    if (events.some(event => event.type === \"tool-call\")) throw Error(\"fixture refuses tool calls\");\n    return {_tag:\"Completed\", needsContinuation: events.some(event => event.type === \"text-delta\" && event.text === \"follow\")};\n  } });\n}};",
  "@opencode/core/bus": "export const Service = \"bus\";",
  "@opencode/core/snapshot": "export const Service = \"snapshot\";",
  "@opencode/core/tool-output": "export const Service = \"tool-output\";",
  "@opencode/core/tool": "export const Error = class extends globalThis.Error {};",
  "@opencode/core/session/compaction": "export const estimateContext = ({length}) => length;",
  "workflow/opencode-runtime/selection.mjs": "export async function selectNativeTools(_ref, tools) {\n  if (tools.length) throw Error(\"fixture refuses tool selection\"); return tools;\n}",
  "workflow/opencode-runtime/repair.mjs": "export async function repairNativeCall(){throw Error(\"fixture refuses tool repair\");}",
  "workflow/opencode-runtime/context-projection.mjs": "export async function nativeContext(_input, messages){return messages;}",
  "workflow/opencode-runtime/retry.mjs": "export async function createRetryDelay(){return () => undefined;}"
};
const worker = "import { registerHooks } from \"node:module\";\nconst bundle = JSON.parse(process.argv[1]);\nconst mode = process.argv[2];\nconst base = \"file:///proteus-fixture/\";\nglobalThis.ownershipCopies = [];\nregisterHooks({\n  resolve(specifier, context, next) {\n    if (specifier.startsWith(\"node:\")) return next(specifier,context);\n    const url = specifier.startsWith(\".\") || specifier.startsWith(\"file:\")\n      ? new URL(specifier, context.parentURL ?? base).href\n      : base + \"external/\" + specifier;\n    if (!(url.slice(base.length) in bundle)) throw Error(\"Unexpected fixture import \"+url);\n    return {url, shortCircuit:true};\n  },\n  load(url, context, next) {\n    if (!url.startsWith(base)) return next(url,context);\n    return {format:\"module\",source:bundle[url.slice(base.length)],shortCircuit:true};\n  },\n});\nif (mode === \"broker\") {\n  await import(base + \"workflow/opencode-runtime/worker.mjs\");\n} else {\n  const { workflow } = await import(base + \"workflow/opencode-runtime/workflow.mjs\");\n  const logs = [];\n  const message = {id:\"answer\", role:\"Assistant\", parts:[{part_id:\"answer-part\", payload:{Text:{text:\"before\"}}}]};\n  const history = [{id:\"user\", role:\"User\", parts:[{part_id:\"user-part\", payload:{Text:{text:\"task\"}}}]}];\n  const result = await workflow({task:{cwd:\"/fixture\",text:\"direct\"},history,\n    runtime:{model_ref:{provider:\"fixture\",model:\"mock\"},instructions:[],reasoning:{},execution_id:\"test\"}}, {\n    signal: new AbortController().signal, async hostCall(method,params) {\n      logs.push(JSON.stringify([method,params]));\n      if (method === \"host.context.build\") return {chunks:[],token_estimate:null};\n      if (method === \"host.tools.select\") return {output:{tools:[]}};\n      if (method === \"host.context.prepare\") return {output:{changed:false},target:null};\n      if (method === \"host.model.stream.start\") return {stream_id:\"s\"};\n      if (method === \"host.model.stream.next\")\n        return {type:\"response\",response:{messages:[message],tool_calls:[],finish_reason:\"Stop\",usage:null}};\n      if (method === \"host.history.checkpoint\") {\n        message.parts[0].payload.Text.text=\"after mutable in-process acknowledgement\";\n        return {revision:null};\n      }\n      if (method === \"host.events.emit\") return {};\n      throw Error(\"Unexpected in-process method \" + method);\n    },\n  });\n  if (result.result.output.text !== \"after mutable in-process acknowledgement\") throw Error(\"direct mutation changed\");\n  process.stdout.write(JSON.stringify({result,logs,history})+\"\\n\");\n}\nprocess.stderr.write(JSON.stringify({copies:globalThis.ownershipCopies})+\"\\n\");";

const input = process.argv.length > 2
    ? process.argv.slice(2).map(root => Object.fromEntries(local.map(path => [path, readFileSync(resolve(root,path),"utf8")])))
    : JSON.parse(readFileSync(0,"utf8"));

function instrument(source) {
    let found=0;
    source=source.replace(/(^ +)(messages = \[\.\.\.messages(?:, \.\.\.reply\.messages)?\];)$/m,
        (_,sp,statement)=>(found++,sp+"globalThis.ownershipCopies.push([task.text,messages.length]);\n"+sp+statement));
    assert.equal(found,1);
    return source;
}
function message(id, text, role = "User") {
    return {id,role,phase:null,parts:[{part_id:id+"-part",provenance:role==="Assistant"?"model":"user",scope:"conversation",payload:{Text:{text}}}],name:null,tool_call_id:null,metadata:null};
}
const binding = {slot:"workflow",module_id:"opencode_loop",contract_version:"v1",composition:"select_one",module_config:{},host_features:[]};
const terminal = (rows, finish_reason="Stop") => ({type:"response",response:{messages:rows,tool_calls:[],finish_reason,usage:null}});
const statusCodes = {
    error:"fixture rejected the checkpoint", cancel:"Invocation canceled: user",
    overflowNull:"durable checkpoint acknowledgement", overflowError:"fixture rejected the checkpoint",
    badFinish:"Model stopped with Error", prepareError:"fixture rejected the checkpoint",
};
const cases = [
    ...[1,2,19,500].flatMap(n => [0,1,null,"absent","error","cancel"].map(ack =>
        ({name:n+"/"+String(ack), n, ack, follow: n!==2, context:n===19, continuation:n===2}))),
    ...[0,1,null,"err"].flatMap(prepare => [0,null].map(ack =>
        ({name:"prepare/"+prepare+"/"+ack, n:5, prepare, ack, follow:true, context:true}))),
    ...[1,null,"err"].map(overflow => ({name:"overflow/"+overflow,n:5,overflow,ack:0,follow:true,context:true})),
    {name:"empty reply",n:11,ack:null,empty:true},
    {name:"bad finish",n:11,ack:0,badFinish:true},
    {name:"50,000 durable",n:50000,ack:0},
    {name:"50,000 no durable ACK",n:50000,ack:null},
];

function sources(raw, count) {
    const bundle={...raw};
    if(count) bundle[workflow]=instrument(bundle[workflow]);
    for(const [id, source] of Object.entries(stubs))
        bundle[id.includes(".mjs") ? id : "external/" + id]=source;
    return bundle;
}
function spawnWorker(bundle, mode) {
    return spawn(process.execPath,["--input-type=module","-e",worker,JSON.stringify(bundle),mode],{stdio:["pipe","pipe","pipe"]});
}
async function runDirect(raw) {
    const child=spawnWorker(sources(raw,false),"direct");
    const buffers=[];
    const err=[];
    child.stdout.on("data",chunk=>buffers.push(chunk));
    child.stderr.on("data",chunk=>err.push(chunk));
    child.stdin.end();
    const [code, signal] = await once(child,"close");
    assert.equal(code,0,Buffer.concat(err).toString());
    assert.equal(signal,null);
    return Buffer.concat(buffers).toString();
}
async function runBroker(raw, count) {
    const test=spawnWorker(sources(raw,count),"broker");
    const killTimer=setTimeout(()=>test.kill(),30000);
    const close=once(test,"close");
    const err=[];
    test.stderr.on("data",chunk=>err.push(chunk));
    const stream=createInterface({input:test.stdout,crlfDelay:Infinity})[Symbol.asyncIterator]();
    let frames=0, bytes=0;
    const hash=createHash("sha256");
    test.stdout.on("data", chunk => { bytes+=chunk.length; hash.update(chunk); });
    const encode=frame=>JSON.stringify({jsonrpc:"2.0",...frame})+"\n";
    const send=frame=>test.stdin.write(encode(frame));
    async function next() {
        const got=await stream.next();
        assert.equal(got.done,false,"worker stdout closed: "+Buffer.concat(err));
        ++frames;
        return JSON.parse(got.value);
    }
    const result=[];
    try {
        send({id:"h:1:0",method:"initialize",params:{protocol_version:"proteus.component/v1",component_id:"fixture",exports:[binding]}});
        assert.equal((await next()).result.exports[0].module_id,"opencode_loop");
        for(const [index,c] of cases.entries()) {
            const id="h:1:"+(index+1);
            const history = Array.from({length:c.n},(_,i)=>message("msg"+i,"message "+i,i%2===0?"User":"Assistant"));
            const runtime={model_ref:{provider:"fixture",model:"mock"},instructions:[],reasoning:{},execution_id:"test"};
            if(c.continuation) runtime.continuation={history:{new_messages:[message("seed","from prior worker","Assistant")],
                history_replacement:null,compactions:[]}};
            send({id,method:"run",params:{export:{slot:"workflow",module_id:"opencode_loop"},
                lineage:{root_invocation_id:id,parent_invocation_id:null,depth:0},
                params:{task:{cwd:"/fixture",text:c.name},history,runtime}}});
            let sample=0, checkpoints=0, preparations=0, firstCheckpointRows, firstFollowingLast;
            for(;;) {
                const frame=await next();
                if(frame.id===id){
                    const status=frame.result?.status;
                    let failure;
                    if(c.ack==="error" || c.ack==="cancel") failure=statusCodes[c.ack];
                    if(c.badFinish) failure=statusCodes.badFinish;
                    if(c.prepare==="err") failure=statusCodes.prepareError;
                    if(c.overflow===null) failure=statusCodes.overflowNull;
                    if(c.overflow==="err") failure=statusCodes.overflowError;
                    if(failure){
                        assert.equal(status,"error",c.name);
                        assert.ok(frame.result.failure.message.includes(failure),JSON.stringify(frame));
                        if(c.ack==="error" || c.ack==="cancel")
                            assert.equal(frame.result.failure.history.new_messages.at(-1).id,"answer1");
                    }else{
                        assert.equal(status,"success",c.name+": "+JSON.stringify(frame.error??frame.result?.failure));
                        assert.equal(frame.result.result.output.text,c.empty?"":"done");
                        if(c.follow){
                            assert.equal(sample,c.overflow===1?3:2,c.name);
                            assert.equal(firstFollowingLast, c.prepare===null && c.ack===null?"answer1":
                                c.ack===null || c.ack==="absent"?"answer1":(c.prepare!==undefined || c.overflow!==undefined)?"host2":"host1",
                                c.name);
                        }else assert.equal(sample,1,c.name);
                    }
                    result.push({c:c.name,status,sample,checkpoints,firstCheckpointRows});
                    break;
                }
                assert.equal(frame.params?.invocation_id,id);
                const p=frame.params.params;
                const reply=result=>send({id:frame.id,result});
                switch(frame.method){
                case "host.events.emit": reply({}); break;
                case "host.context.build":
                    reply({chunks:c.context ? [{source:"fixture",content:"inert context"}] : [],token_estimate:null}); break;
                case "host.tools.select": reply({output:{tools:[]}}); break;
                case "host.context.prepare": {
                    preparations++;
                    const isOverflow=p.input.reason==="context_window_exceeded";
                    if((c.prepare!==undefined && preparations===1) || isOverflow){
                        reply({output:{changed:true,messages:[message("prepared","accepted preparation")],
                            user_message_replacements:[],token_estimate:17,original_token_estimate:33},
                            target:{revision:0,execution_id:"test"}});
                    } else reply({output:{changed:false},target:null});
                    break;
                }
                case "host.model.stream.start":
                    sample++;
                    if(c.follow && (sample===2&&c.overflow!==1 || sample===3&&c.overflow===1))
                        firstFollowingLast=p.request.messages.at(-1).id;
                    if(c.context) assert.ok(p.request.messages.find(row=>row.parts[0]?.payload?.Context),c.name);
                    reply({stream_id:"fixture"}); break;
                case "host.model.stream.next":
                    if(c.overflow!==undefined && sample===1)
                        reply({type:"error",failure:{kind:"context_window_exceeded",message:"fixture capacity",completed_messages:[]}});
                    else {
                        const follow = c.follow && sample === (c.overflow===1 ? 2 : 1);
                        reply(terminal(c.empty?[]:[message("answer"+sample,follow?"follow":"done","Assistant")],
                            c.badFinish?"Error":"Stop"));
                    }
                    break;
                case "host.history.checkpoint": {
                    checkpoints++;
                    assert.deepEqual(p.tool_results,[]);
                    if(!p.preparation_target&&!firstCheckpointRows) firstCheckpointRows=JSON.stringify(p.history.new_messages.map(x=>x.id));
                    const ack=p.preparation_target ? (c.prepare!==undefined?c.prepare:c.overflow) : c.ack;
                    if(ack==="error" || ack==="err"){
                        send({id:frame.id,error:{code:-32000,message:"fixture rejected the checkpoint"}});
                        break;
                    }
                    if(ack==="cancel"){
                        send({method:"$/cancelRequest",params:{invocation_id:id,cause:"user"}});
                        reply({revision:null}); // The real broker must consume one late callback safely.
                        break;
                    }
                    if(ack==="absent"){reply({});break;}
                    if(ack===null){reply({revision:null});break;}
                    const accepted=[...(p.history.history_replacement??history),...p.history.new_messages,
                        message("host"+checkpoints,"accepted owner","Assistant")];
                    reply({history:p.history,messages:accepted,revision:ack});
                    break;
                }
                default: throw Error("Fixture refuses "+frame.method);
                }
            }
        }
    } finally {
        test.stdin.end();
        clearTimeout(killTimer);
    }
    const [code, signal]=await close;
    assert.equal(code,0,Buffer.concat(err).toString());
    assert.equal(signal,null);
    return {frames,bytes,sha256:hash.digest("hex"),result,
        copies:JSON.parse(Buffer.concat(err)).copies};
}
assert.equal(input.length%2,0);
for(let i=0;i<input.length;i+=2){
    const old=input[i], revised=input[i+1];
    const DirectA=await runDirect(old), DirectB=await runDirect(revised);
    assert.equal(DirectA,DirectB,"non-broker direct mutation exact");
    const a=await runBroker(old,false), b=await runBroker(revised,false);
    assert.deepEqual(a,b,"exact real broker bytes plus scenario results");
    const countsA=await runBroker(old,true), countsB=await runBroker(revised,true);
    const {copies: before,...observedA}=countsA, {copies: after,...observedB}=countsB;
    const {copies: _a,...plainA}=a, {copies: _b,...plainB}=b;
    assert.deepEqual(observedA,plainA); assert.deepEqual(observedB,plainB);
    const ownable = cases.filter(c => c.prepare===undefined && c.overflow===undefined && !c.badFinish);
    const retained = ownable.filter(c => c.ack===null || c.ack==="absent");
    assert.deepEqual(before,ownable.map(c => [c.name,c.n]));
    assert.deepEqual(after,retained.map(c => [c.name,c.n]));
    assert.deepEqual(before.filter(([,n])=>n===50000),[["50,000 durable",50000],["50,000 no durable ACK",50000]]);
    assert.deepEqual(after.filter(([,n])=>n===50000),[["50,000 no durable ACK",50000]]);
    console.log(JSON.stringify({base:i/2,cases:cases.length,frames:a.frames,bytes:a.bytes,sha256:a.sha256,
        checkpoints:a.result.reduce((n,r)=>n+r.checkpoints,0),copyCounts:[before.length,after.length],
        copyRows:[before.reduce((sum,[,n])=>sum+n,0),after.reduce((sum,[,n])=>sum+n,0)],largeCopies:[2,1],directExact:true}));
}
