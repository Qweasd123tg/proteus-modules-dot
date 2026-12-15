import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const open = async (tag, file) => import(pathToFileURL(resolve(tag, file)));
const [left, right] = process.argv.slice(2);
const load = async tag => ({
    ...(await open(tag, 'components/pi-runtime-js/messages.mjs')),
    ...(await open(tag, 'model/pi-provider/response.mjs')),
});
const [old, fresh] = await Promise.all([load(left), load(right)]);
const model = { id: 'fixture', provider: 'local', api: 'synthetic' };
const text = { payload: { Text: { text: 'line №1 🔍' } } };
const missing = Symbol('omit');
const hash = createHash('sha256');
let cases = 0;
function compare(label, before, after) {
    assert.deepStrictEqual(after, before, label);
    // JSON equality also verifies property order, not covered by an object comparison.
    const bytes = JSON.stringify(before);
    assert.equal(JSON.stringify(after), bytes, label + ' wire order');
    hash.update(label + ':' + bytes + '\n');
    cases++;
}
function fromNative(api, counts) {
    const raw = {
        role: 'assistant', model: model.id, api: model.api, provider: model.provider,
        timestamp: 0, stopReason: 'stop', responseId: 'r1', endTurn: true,
        content: [], usage: counts,
    };
    const answer = api.canonicalAnswer(raw, 'a1');
    assert.equal(answer.messages[0].metadata.pi_native.header.usage, counts, 'native header remains native');
    return answer;
}
function fromCanonical(api, counts) {
    const row = { id: 'a1', role: 'Assistant', parts: [text], metadata: { pi_usage: counts } };
    const history = api.piMessage(row, model, new Map());
    const replay = api.assistant({ messages: [row], usage: counts, finish_reason: 'Stop', end_turn: true }, model);
    assert.deepEqual(history.usage, replay.usage);
    return { decoded: api.usage(counts), history, replay };
}
function record(keys, values) {
    return Object.fromEntries(keys.flatMap((k, i) => values[i] === missing ? [] : [[k,values[i]]]));
}
const canonicalKeys = ['input_tokens','output_tokens','cached_input_tokens','cache_creation_input_tokens','reasoning_output_tokens'];
const piKeys = ['input','output','cacheRead','cacheWrite','reasoning'];
const inputs = [missing, undefined, null, -0, 1, 100, 0xffffffff];
const outputs = [missing, null, -0, 47];
const read = [missing, null, 0, 21];
const write = [missing, null, 0, 13];
const reasons = [missing, undefined, null, -0, 3];
for (const i of inputs) for (const o of outputs) for (const r of read) for (const w of write)
    for (const n of reasons) {
        const vals = [i,o,r,w,n];
        const cv = record(canonicalKeys, vals);
        const pv = record(piKeys, vals);
        compare('canonical to Pi/history/final', fromCanonical(old,cv), fromCanonical(fresh,cv));
        compare('native to model/v1/header', fromNative(old,pv), fromNative(fresh,pv));
        if ([i,o,r,w].every(Number.isInteger) && (n === missing || n == null || Number.isInteger(n))) {
            const before = fromNative(old,pv), after = fromNative(fresh,pv);
            compare('native via canonical back to Pi', fromCanonical(old,before.usage), fromCanonical(fresh,after.usage));
        }
    }
for (const extra of [undefined,null,0,-1,[],{},false,'fixture',NaN,Infinity,JSON.parse('{"__proto__":{"cached_input_tokens":12}}')]) {
    compare('scalar or inherited legacy state', fromCanonical(old,extra), fromCanonical(fresh,extra));
}
const legacy = { role: 'Assistant', parts: [text], metadata: {
    pi_usage: { input_tokens:44, output_tokens:15, cached_input_tokens:3, cache_creation_input_tokens:8 },
    pi_native: { content:[], usage:{ input:123, output:56, cacheRead:98, cacheWrite:101, reasoning:66 } },
} };
compare('old native header retains precedence', old.piMessage(legacy,model,new Map()), fresh.piMessage(legacy,model,new Map()));
function access(api, path, keys, mode) {
    const reads=[];
    const value=Object.fromEntries(keys.map((k,i)=>[k,i+2]));
    const p = new Proxy(value,{get(o,k,r){
        reads.push(String(k));
        if (mode==='throw' && reads.length===4) throw new Error('fixture fourth counter');
        return Reflect.get(o,k,r);
    }});
    try {
        const result=path==='canonical' ? api.usage(p) : fromNative(api,p).usage;
        return { reads,result };
    } catch (error) { return { reads,error:error.message,kind:error.name }; }
}
for (const mode of ['normal','throw']) {
    compare('canonical getter order',access(old,'canonical',canonicalKeys,mode),access(fresh,'canonical',canonicalKeys,mode));
    compare('Pi getter order',access(old,'pi',piKeys,mode),access(fresh,'pi',piKeys,mode));
}
const witness = fromCanonical(fresh,{ input_tokens:100,output_tokens:31,cached_input_tokens:13,
    cache_creation_input_tokens:17,reasoning_output_tokens:0 }).decoded;
assert.deepEqual(witness,{input:70,output:31,reasoning:0,cacheRead:13,cacheWrite:17,totalTokens:131,
    cost:{input:0,output:0,cacheRead:0,cacheWrite:0,total:0}});
assert.deepEqual(fromNative(fresh,witness).usage,{input_tokens:100,output_tokens:31,cached_input_tokens:13,
    cache_creation_input_tokens:17,reasoning_output_tokens:0});
console.log(left,right,cases,hash.digest('hex'));
