import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { Socket } from 'node:net';
globalThis.fetch = Socket.prototype.connect = () => { throw Error("fixture has no network"); };

const [oldPath,newPath]=process.argv.slice(2);
async function load(prefix){
  const use=(service,path)=>import(pathToFileURL(resolve(prefix,"share",service+"-runtime",path)));
  return {
    collector:(await use("opencode","model/opencode-provider/response.mjs")).NativeResponseCollector,
    answer:(await use("pi","model/pi-provider/response.mjs")).canonicalAnswer,
    readPi:(await use("pi","components/pi-runtime-js/messages.mjs")).usage,
  };
}
const a=await load(oldPath), b=await load(newPath);
const wire=["input_tokens","output_tokens","cached_input_tokens","cache_creation_input_tokens","reasoning_output_tokens"];
const oc=["inputTokens","outputTokens","cacheReadInputTokens","cacheWriteInputTokens","reasoningTokens"];
const pi=["input","output","cacheRead","cacheWrite","reasoning"];
const max=0xffff_ffff;
const ocValues=[undefined,null,0,max,max+1,-1,1.5];
const piValues=[undefined,null,0,-1,4,max+1];
const counts={native:0,nativeUsage:0,nativeAbsent:0,nativeRefused:0,pi:0,access:0};
const sha=createHash('sha256');
function* cases(values,n,prefix=[]){
  if(!n){yield prefix;return;}
  for(const v of values)yield* cases(values,n-1,[...prefix,v]);
}
function access(names,values,seen){
  return Object.defineProperties({},Object.fromEntries(names.map((name,i)=>
      [name,{enumerable:true,get(){seen.push(name);return values[i];}}])));
}
function runOC(implementation, values){
  const model=new implementation.collector("fixture");
  const seen=[];
  const usage=access(oc,values,seen);
  try {
    const events=model.push({type:"finish",reason:{normalized:"stop"},usage});
    const reply=model.finish();
    return {reply,events,seen};
  }catch(error) { return {message:error.message,code:error.code,seen}; }
}
function compare(x,y){
  assert.deepStrictEqual(x,y);assert.equal(JSON.stringify(x),JSON.stringify(y));
  sha.update(JSON.stringify(x)+"\n");
}
for(const values of cases(ocValues,5)){
  const former=runOC(a,values), latter=runOC(b,values);
  compare(former,latter);counts.native++;
  const invalid=values.findIndex(n=>n!==undefined && (!Number.isInteger(n)||n<0||n>max));
  if(invalid>=0) {
    assert.deepEqual(latter,{message:"Invalid native model token count",code:"OPENCODE_MALFORMED_OUTPUT",seen:oc.slice(0,invalid+1)});
    counts.nativeRefused++;
  }else if(values[0]===undefined || values[1]===undefined) {
    assert.equal(latter.reply.usage,null);
    assert.equal(latter.events.some(x=>x.Usage!==undefined),false);
    counts.nativeAbsent++;
  }else {
    assert.deepEqual(Object.keys(latter.reply.usage),wire);
    assert.deepEqual(Object.values(latter.reply.usage),values.map(x=>x??null));
    assert.strictEqual(latter.events[0].Usage.usage,latter.reply.usage);
    counts.nativeUsage++;
  }
}
function runPi(impl,values){
  const seen=[];
  const usage=access(pi,values,seen);
  const reply=impl.answer({role:"assistant",content:[],stopReason:"stop",usage,model:"fixture"},"fixture");
  // Don't serialize the original getter-backed native usage snapshot in metadata.
  return {canonical:reply.usage,seen:[...seen],decoded:impl.readPi(reply.usage)};
}
for(const values of cases(piValues,5)){
  const former=runPi(a,values), latter=runPi(b,values);
  compare(former,latter);counts.pi++;
  const [input,output,cached,written,reasoning]=values;
  assert.deepEqual(Object.keys(latter.canonical),wire);
  assert.deepStrictEqual(Object.values(latter.canonical),[input+cached+written,output,cached,written,reasoning??null]);
  assert.equal(latter.decoded.output,output??0); // Pi output includes reasoning.
  assert.deepEqual(latter.seen,["input","cacheRead","cacheWrite","output","cacheRead","cacheWrite","reasoning"]);
}
for(const values of [[null,null,null,1,2],[0,0,0,0,0],[max,max,null,33,undefined],[100,7,80,28,4]]){
  const watch=impl=>{
      const read=[];
      return [impl.readPi(access(wire,values,read)),read];
  };
  compare(watch(a),watch(b));counts.access++;
}
console.log(JSON.stringify(counts),sha.digest('hex'));
