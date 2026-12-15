import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { Socket } from "node:net";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [left, right] = process.argv.slice(2);
globalThis.fetch = Socket.prototype.connect = () => { throw Error("unexpected network"); };
const hook=registerHooks({load(url,ctx,next){
    const loaded=next(url,ctx);
    if (!url.endsWith('/model/pi-provider/adapter.mjs')) return loaded;
    return {...loaded,source:Buffer.from(loaded.source).toString()+'\nexport { VisibleDeltas };\n'};
}});
const load=(tag,path)=>import(pathToFileURL(resolve(tag,path)).href);
async function open(tag){
    const { VisibleDeltas }=await load(tag,'model/pi-provider/adapter.mjs');
    const { NativeResponseCollector }=await load(tag,'model/opencode-provider/response.mjs');
    return {VisibleDeltas,NativeResponseCollector};
}
const [before,after]=await Promise.all([open(left),open(right)]);
hook.deregister();
const hash=createHash("sha256");
const UUID=/\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/g;
let checks=0;
const blanks=[""," ","\r\n","\u0009\u000b","\u0085","\u00a0\u1680","\u2000\u200a","\u2028\u2029\u202f\u205f\u3000"];
const visible=["a","🟢","\ufeff","\u200b","\u180e","\u0085f\u00a0"];
function capture(fn){
    try {return {value:fn()};} catch (e){return {error:{name:e.name,message:e.message,code:e.code}};}
}
function compare(label,get,expect){
    const a=capture(()=>get(before));
    const b=capture(()=>get(after));
    const detail=a.error??a.value;
    const encode=v=>JSON.stringify(v).replace(UUID,'<random-id>');
    assert.equal(encode(b),encode(a),label);
    if(expect)expect(detail);
    hash.update(label+":"+encode(a)+"\n");
    checks++;
    return detail;
}
for(const blank of blanks)for(const v of visible)for(const priorVisible of [false,true]){
    const witness=compare('pi display',api=>{
        const state=new api.VisibleDeltas();
        const events=[];
        if(priorVisible){events.push(state.push(1,'prior'));state.end(1);}
        events.push(state.push(0,blank),state.push(0,v),state.push(0,'\u00a0'));
        events.push(state.push(2,blank),state.end(2),state.push(3,'next'));
        return events;
    });
    const end=witness.slice(priorVisible?1:0);
    assert.deepEqual(end,[undefined,(priorVisible?'\n':'')+blank+v,'\u00a0',undefined,undefined,'\nnext']);
}
for(const blank of blanks)for(const v of visible)for(const kind of ["text","reasoning"])
  for(const projection of [true,false]) {
    const witness=compare('OpenCode display '+kind+' '+projection,api=>{
        const stage=new api.NativeResponseCollector("fixture-id");
        const get=(type,id,text)=>({type:kind+'-'+type,id,...(text!==undefined?{text}:{})});
        const frames=[];
        const push=(type,id,text,display=projection)=>frames.push(stage.push(get(type,id,text),display));
        push('start','z');push('delta','z',blank);push('end','z',blank);
        push('start','a');push('delta','a',blank);push('delta','a',v);
        push('end','a',blank+v+'\u00a0',true);
        push('start','b');push('end','b','visible');
        return frames;
    });
    const ev=(s)=>kind==="text"?{TextDelta:{message_id:"fixture-id",phase:null,text:s}}:
        {ReasoningDelta:{message_id:"fixture-id",text:s}};
    assert.deepEqual(witness,[
        [],[],[],[],[],projection?[ev(blank+v)]:[],[ev('\u00a0')],[],projection?[ev('\nvisible')]:[],
    ]);
  }
for(const kind of ["text","reasoning"]) {
    compare("OpenCode authoritative shorter correction",api=>{
        const a=new api.NativeResponseCollector("m");
        return [a.push({type:kind+'-delta',id:'x',text:'a😀b'}),
            a.push({type:kind+'-end',id:'x',text:'a'}),
            a.push({type:'finish',reason:{normalized:'stop'}}),a.response];
    });
    compare("OpenCode malformed delta preserves refusal",api=>{
        return new api.NativeResponseCollector("m").push({type:kind+'-delta',id:'x',text:false});
    },err=>assert.deepEqual(err,{name:"Error",message:"Native text must be a string",code:"OPENCODE_MALFORMED_OUTPUT"}));
    compare("OpenCode late delta preserves refusal",api=>{
        const a=new api.NativeResponseCollector("m");
        a.push({type:kind+'-end',id:'x',text:'x'});
        return a.push({type:kind+'-delta',id:'x',text:'late'});
    },err=>assert.deepEqual(err,{name:"Error",message:"Native content continued after its end",code:"OPENCODE_MALFORMED_OUTPUT"}));
}
compare("Pi whitespace block end does not retain discarded prefix",api=>{
    const s=new api.VisibleDeltas();
    return [s.push(0,'\u00a0'),s.end(0),s.push(0,'new'),s.push(1,'🟢'),s.push(0,'later')];
},values=>assert.deepEqual(values,[undefined,undefined,'new','\n🟢','later']));
console.log(left,right,checks,hash.digest("hex"));
