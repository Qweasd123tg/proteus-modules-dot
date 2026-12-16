
import assert from "node:assert/strict";
import { gunzipSync } from "node:zlib";
const s=JSON.parse(gunzipSync(Buffer.from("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","base64")).toString("utf8"));
const data=source=>"data:text/javascript;base64,"+Buffer.from(source).toString("base64");
const dep=Object.fromEntries(Object.entries(s.deps).map(([name,src])=>[name,data(src)]));
const crypto=data("export function randomUUID(){return 'fixture-id-'+(++globalThis.fixtureCounter);}");
function bind(source,replacements) {
 for(const [from,to] of Object.entries(replacements)){
   assert.ok(source.includes(from),from);
   source=source.replaceAll(JSON.stringify(from),JSON.stringify(to));
   source=source.replaceAll("'"+from+"'",JSON.stringify(to));
 }
 return source;
}
const response=version=>bind(s.edits["model/opencode-provider/response.mjs"][version],{
 "node:crypto":crypto,
 "./part-fields.mjs":dep.fields,
 "../../components/model-runtime-js/token-usage.mjs":dep.tokens,
 "../../components/model-runtime-js/visible-delta.mjs":dep.visible,
 "../../components/model-runtime-js/response.mjs":dep.response,
 "../../components/model-runtime-js/opencode/finish.mjs":dep.finish,
 "../../components/model-runtime-js/tool-call.mjs":dep.toolCall,
});
function countProjection(source) {
 const lines=source.split("\n");
 let points=0;
 const replaced=lines.map(line=>{
    if (/^\s*return \[\{ ToolCall(?:Delta|Finished):/.test(line)) {
       points++;
       return line.replace("return ", "return countProjected(").replace(/\];$/," ]);");
    }
    if(/^[ \t]*: \[reasoningDelta\(this.messageId, delta\)\];$/.test(line)){
       points++;
       return line.replace(": [reasoningDelta",": [reasoningDelta").replace(/\];$/, "]);");
    }
    if (/^\s*return type === 'text'$/.test(line)) return line.replace("return type","return countProjected(type");
    if (/^\s*events\.push\(\{ Done:/.test(line)) {
      points++;
      return line+"\n            globalThis.projectedFrameCounter += events.length;";
    }
    return line;
 });
 assert.equal(points,5);
 return "const countProjected = frames => {globalThis.projectedFrameCounter += frames.length;return frames;};\n"+replaced.join("\n");
}
const fixtureNoRuntime=data("export function createNativeRuntime(){throw Error('Unexpected real runtime');}");
const fixtureNoCred=data("export function createCredentialReader(){throw Error('Unexpected credential lookup');}");
const fixtureNoQuota=data("export function createGoQuotaReader(){throw Error('Unexpected quota');}");
const fixtureNoFx=data([
 "export const Effect={runPromise:run=>run(),promise:body=>body(),provide:()=>null};",
 "export const LLMClient={stream:()=>globalThis.fixtureNative.events,layer:null};",
 "export const RequestExecutor={fetchLayer:null};",
 "export const Stream={runForEach:(events,callback)=>({pipe:()=>async()=>{",
 "  for(const event of events) await callback(event);",
 "  if(globalThis.fixtureNative.fail) throw Object.assign(new Error('fixture disconnect'),{reason:{_tag:'Transport'}});",
 "}})};",
].join("\n"));
const fixtureRequest=data("export function toNativeRequest(request, model){return {request,model};}");
function adapter(version,{count=false}={}) {
 const src=response(version);
 const wrapped=count?countProjection(src):src;
 return data(bind(s.edits["model/opencode-provider/adapter.mjs"][version],{
  "node:crypto":crypto, "./deferred-import.mjs":dep.deferred,
  "../../workflow/opencode-runtime/node_modules/effect/dist/index.js":fixtureNoFx,
  "../../workflow/opencode-runtime/node_modules/@opencode/ai/dist/route/client.js":fixtureNoFx,
  "../../workflow/opencode-runtime/node_modules/@opencode/ai/dist/route/executor.js":fixtureNoFx,
  "./runtime.mjs":fixtureNoRuntime, "./credentials.mjs":fixtureNoCred, "./config-schema.mjs":dep.config,
  "../../components/model-runtime-js/descriptor.mjs":dep.descriptor,
  "../../components/model-runtime-js/opencode-go-quota.mjs":fixtureNoQuota,
  "../../components/model-runtime-js/event-delivery.mjs":dep.delivery,
  "./messages.mjs":fixtureRequest, "./response.mjs":data(wrapped),
 }));
}
const text=(type='delta',id='text',text='sample')=>({type:'text-'+type,id,text});
const thinking=(type='delta',id='think',text='reflection')=>({type:'reasoning-'+type,id,text});
const tool=(type='input-delta',id='call',fields={})=>({type:'tool-'+type,id,name:'fixture',text:'piece',...fields});
const done=(normalized='stop',usage={inputTokens:123,outputTokens:0})=>({type:'finish',reason:{normalized,raw:'fixture'},usage});
const transport=()=>Object.assign(new Error('inert transport rejection'),{reason:{_tag:'Transport'}});
const step=()=>({type:'step-start'});
const legitimate=[step(),text('start'),text('delta','text','   '),text('delta','text','hi'),
 thinking('delta'),text('end','text','   hi!'),thinking('end','think','reflection'),
 {type:'step-finish',usage:{inputTokens:88,outputTokens:7},providerMetadata:{display:'dummy'}},done()];
const deltaBurst=[step(),tool('input-start'),...Array.from({length:8192},()=>tool()),
 tool('input-end'),tool('call','call',{input:{text:'completed data'}}),done('tool-calls')];
const fixtures=[
 {name:'empty',events:[]}, {name:'text flow',events:legitimate},
 {name:'ignored then eof',events:[step(),text('end','blank','   ')]},
 {name:'visible end alone then eof',events:[text('end')]},
 {name:'reasoning end alone then eof',events:[thinking('end')]},
 {name:'tool delta alone then eof',events:[tool()]},
 {name:'tool end alone then eof',events:[tool('input-end')]},
 {name:'bad text start',events:[text('start','')]}, {name:'bad text end',events:[text('end','')]},
 {name:'bad reasoning end type',events:[thinking('end','r',3)]},
 {name:'tool incomplete',events:[tool(),done('tool-calls')]},
 {name:'tool input type',events:[tool('input-delta','call',{text:5})]},
 {name:'duplicate tool start',events:[tool('input-start'),tool('input-start')]},
 {name:'tool call too early',events:[tool('call','call',{input:null}),done()]},
 {name:'ordinary tool terminal',events:[tool('input-start'),tool('input-delta'),
  tool('input-end'),tool('call','call',{input:{text:'fixture'}}),done('tool-calls')]},
 {name:'metadata-only finish',events:[{type:'step-finish',providerMetadata:{what:'fixture'}},done()]},
 {name:'bad finish reason',events:[done('unknown-ordinary-finish')]},
 {name:'bad optional native usage',events:[done('stop',{inputTokens:5,reasoningTokens:-1})]},
 {name:'after terminal',events:[...legitimate,step()]},
 {name:'provider reports error',events:[step(),{type:'provider-error',classification:'incomplete-stream'}]},
 {name:'provider invalid normal shape',events:[{type:'ordinary-unrecognized'}]},
 {name:'first-read disconnection',events:[step()],fail:true},
 {name:'started disconnection',events:[text()],fail:true},
 {name:'late disconnection includes message',events:legitimate,fail:true},
 {name:'host callback rejection marker',events:legitimate,rejectEmit:1},
 {name:'long delta stream',events:deltaBurst},
];
let seed=3121;
function pick(n){seed=(Math.imul(seed,1103515245)+12345)>>>0;return seed%n;}
const parts=[step(),text(),text('end'),thinking(),thinking('end'),tool(),tool('input-end'),tool('call','call',{input:{n:1}}),done(),done('tool-calls'),{type:'ordinary-unknown'}];
for(let i=0;i<480;i++)fixtures.push({name:'generated '+i,events:Array.from({length:2+pick(12)},()=>parts[pick(parts.length)]),fail:i%11===0});

for(let i=0;i<384;i++) {
  const bs=step(), textId="t"+i, reasonId="r"+i, toolId="f"+i;
  const events=[bs];
  if(i%4<3) events.push(text('start',textId),text('delta',textId,'  '),text('delta',textId,'hello '+i),text('end',textId,'  hello '+i+'!'));
  if(i%5<3) events.push(thinking('start',reasonId),thinking('delta',reasonId,'think '+i),thinking('end',reasonId,'think '+i));
  if(i%3===1) events.push(tool('input-start',toolId),tool('input-delta',toolId),tool('input-end',toolId),tool('call',toolId,{input:{label:'display '+i}}));
  const final=done(i%3===1?'tool-calls':'stop',{inputTokens:i,outputTokens:i%7,cacheReadInputTokens:0,providerMetadata:{what:'fixture'}});
  events.push(final);
  fixtures.push({name:'generated legal '+i,events});
}

const binding={slot:'model',module_id:'fixture',contract_version:'v1',module_config:{provider:'fixture'}};
async function invoke(module,fixture,stream,override=false) {
 globalThis.fixtureCounter=0;
 globalThis.projectedFrameCounter=0;
 const recorded=[];
 let accesses=0;
 const events=fixture.accessors?[
   {type:'tool-input-delta',id:'m',name:'fixture',
    get text() {accesses++; if(accesses===2) throw Error('intentional fixture accessor error');return 'ordinary';}},
 ]:fixture.events;
 globalThis.fixtureNative={events,fail:fixture.fail};
 const model=module.modelExport(binding,{
  runtime:{async resolve(){return {model:{name:'fixture'}, modelInfo:{providerID:'fixture'}};}},
  credential:async()=>({key:'inert'}),
  ...(override?{async stream(_r,_s,accept){for(const e of events) await accept(e);if(fixture.fail) throw transport();}}:{})
 });
 const result=await model.invoke('stream',{stream, request:{operation:'Complete',model:{model:'fixture'},reasoning:{effort:null}}},{
  signal:new AbortController().signal,
  async hostCall(method,frame){
   assert.equal(method,'host.model.emit');
   if(fixture.rejectEmit===recorded.length) throw transport();
   recorded.push(frame);
  }
 });
 return {visible:JSON.stringify({manifest:model.manifest,result,recorded}),projected:globalThis.projectedFrameCounter,accesses};
}
const actual=await Promise.all(["old","next"].map(v=>import(adapter(v))));
const withCounts=await Promise.all(["old","next"].map(v=>import(adapter(v,{count:true}))));
let cases=0,jsonBytes=0,failures=0,streamCalls=0,completedOnFailure=0;
for (const fixture of fixtures) for(const stream of [false,true]){
 const a=await invoke(actual[0],fixture,stream), b=await invoke(actual[1],fixture,stream);
 assert.equal(a.visible,b.visible,fixture.name+' stream='+stream);
 const result=JSON.parse(b.visible).result;
 cases++;jsonBytes+=Buffer.byteLength(b.visible);
 if(result.terminal.kind!=='response') failures++;
 if(result.terminal.failure?.completed_messages.length) completedOnFailure++;
 streamCalls+=result.event_count;
}
const legacyMock=[];
for(const stream of [false,true]) {
 const fixture={name:'legacy non-JSON stream getter behavior',accessors:true};
 const a=await invoke(actual[0],fixture,stream,true), b=await invoke(actual[1],fixture,stream,true);
 assert.equal(a.visible,b.visible);
 assert.equal(a.accesses,2);assert.equal(b.accesses,2);
 const status=JSON.parse(b.visible).result.terminal.kind;
 assert.equal(status,'request_error','getter error before accepted native output must not mark started');
 legacyMock.push({stream,accesses:b.accesses,status});
}
const burst=[];
for(const stream of [false,true]) {
 const old=await invoke(withCounts[0],fixtures[25],stream), next=await invoke(withCounts[1],fixtures[25],stream);
 assert.equal(old.visible,next.visible);
 assert.equal(old.projected,8197);
 assert.equal(next.projected,stream?8197:0);
 burst.push({stream,frames:[old.projected,next.projected]});
}
// Direct old API, push and alternating consume modes must remain independently usable.
const [oldCollector,nextCollector]=await Promise.all(["old","next"].map(async v=>(await import(data(response(v)))).NativeResponseCollector));
for(const key of ["accept","push","tool","text"]) assert.equal(oldCollector.prototype[key].length,nextCollector.prototype[key].length,key);
function evaluate(C, fixture, mode, newer) {
 globalThis.fixtureCounter=0;
 const c=new C('extra-direct'); const trace=[];
 const capture=fn=>{try{return {result:fn()};}catch(e){return {error:{name:e.name,message:e.message,code:e.code,classification:e.classification}};}};
 for(const [i,event] of fixture.events.entries()) {
   const hidden=mode==='mixed'&&i%2===1;
   const api=mode==='push'?()=>c.push(event,i%2===0)
       :hidden&&newer?()=>c.acceptFinal(event):()=>c.accept(event,!hidden);
   const out=capture(api);
   if(hidden&&!out.error) assert.ok(newer?out.result===undefined:Array.isArray(out.result));
   trace.push({started:c.started,result:hidden&&!out.error?undefined:out});
 }
 return JSON.stringify({trace,completed:c.completedMessages,finish:capture(()=>c.finish())});
}
// Do not race per-process fixture counters across collectors.
let direct=0;
for(const fixture of fixtures.slice(0,25))for(const mode of ['push','mixed']){
 assert.equal(evaluate(oldCollector,fixture,mode,false),evaluate(nextCollector,fixture,mode,true),fixture.name+'/'+mode);
 direct++;
}
for(const version of ["old","next"]){
 const tests=[
  s.edits["model/opencode-provider/tests/response-visibility.test.mjs"][version],
  s.usageTest,
 ];
 for(const test of tests) await import(data(bind(test,{"../response.mjs":data(response(version))})));
}
console.log(JSON.stringify({cases,jsonBytes,failures,streamCalls,completedOnFailure,direct,burst,legacyMock}));
