// Offline differential through both installed adapters. No provider requests.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { Socket } from "node:net";

let network = 0;
globalThis.fetch = Socket.prototype.connect = () => { network++; throw Error("unexpected network"); };
const model = { provider: "opencode-go", id: "fixture", api: "openai-completions", maxTokens: 4096 };
const request = { model: { provider: "pi_codex", model: model.id }, messages: [], tools: [], instructions: [],
    tool_choice: "None", reasoning: {}, sampling: {}, limits: {}, cache: {} };
const terminal = { role: "assistant", provider: model.provider, api: model.api, model: model.id,
    timestamp: 0, stopReason: "stop", usage: {input: 2, output: 1, cacheRead: 0, cacheWrite: 0}, content: [] };

async function adapter(prefix) {
    const imp = rel => import(pathToFileURL(resolve(prefix, "share/pi-runtime", rel)));
    const { modelExport } = await imp("model/pi-provider/adapter.mjs");
    const { ModelRuntime } = await imp("tool/pi-tools/node_modules/@earendil-works/pi-coding-agent/dist/core/model-runtime.js");
    let events;
    const create = ModelRuntime.create;
    ModelRuntime.create = async () => ({
        getModel: () => model,
        streamSimple: () => ({
            async *[Symbol.asyncIterator]() { yield* events; },
            async result() { return terminal; },
        }),
    });
    const worker = modelExport({ module_id: "pi_codex", contract_version: "v1", module_config: { implementation: model.provider } });
    ModelRuntime.create = create;
    const signal = new AbortController().signal;
    return async sequence => {
        events = sequence;
        const captured = [];
        const result = await worker.invoke("stream", { request, stream: true }, {
            signal, hostCall(method, {sequence, event}) {
                assert.equal(method, "host.model.emit");
                assert.equal(sequence, captured.length);
                if (event.TextDelta) assert.equal(event.TextDelta.phase, null);
                const d = event.TextDelta ?? event.ReasoningDelta;
                captured.push([d.message_id, Object.keys(event)[0], d.text]);
            }
        });
        assert.equal(result.terminal.kind, "response");
        assert.equal(result.event_count, captured.length);
        const id = result.terminal.response.messages[0].id;
        for (const event of captured) assert.equal(event.shift(), id);
        return captured;
    };
}

const before = await adapter(process.argv[2]), after = await adapter(process.argv[3]);
const partial = {content:[{type:"thinking"},{type:"thinking"}]};
const hidden = {content:[{type:"thinking",redacted:true}]};
const alphabet = [];
for (const contentIndex of [0,1]) {
    for (const channel of ["text","thinking"]) {
        alphabet.push({type: channel+"_end",contentIndex});
        for (const delta of [""," \u0085","A"]) alphabet.push({type: channel+"_delta",contentIndex,delta,partial});
    }
}
alphabet.push({type:"thinking_delta",contentIndex:0,delta:"[hidden]",partial:hidden});
const hash = createHash("sha256");
let total = 0, frames = 0;
async function compare(seq) {
    const a=await before(seq), b=await after(seq);
    assert.deepEqual(a,b);
    const data=JSON.stringify(a);
    assert(!data.includes("[hidden]"));
    hash.update(data+"\n");
    total++; frames+=a.length;
}
for (let size=0; size<=4; size++) {
    for (let i=0; i<alphabet.length**size; i++) {
        const seq=[];
        for (let j=0,k=i;j<size;j++, k=Math.floor(k/alphabet.length)) seq.push(alphabet[k%alphabet.length]);
        await compare(seq);
    }
}
let rng=20261214;
const next=()=>rng=(Math.imul(rng,1664525)+1013904223)>>>0;
const indices=[undefined, null, "0", 0, 1, 2, 3, 1073741823, -1];
const deltas=["", " x", "Ё", " ", "\u00a0", "\u200d", "\ufeff", "\r\n", "\u3000", "\u2028", "👾", "\u0085", "0", "\ud83d", "\udc7e"];
for (let i=0;i<512;i++) {
    const seq=[];
    for (let j=0;j<120;j++) {
        const e=alphabet[next()%alphabet.length];
        seq.push(e.partial===hidden ? e : {...e,contentIndex:indices[next()%indices.length],delta:deltas[next()%deltas.length]});
    }
    await compare(seq);
}
console.log(JSON.stringify({total,frames,sha256:hash.digest("hex")}));

// Diagnostic pass: tag the private indices, count only operations on those indices.
const many=[];
for (let i=0;i<2048;i++) {
    const contentIndex="pi-probe:"+i;
    for (const delta of ["  ", "Z", "Z"]) many.push({type:"text_delta",contentIndex,delta});
    many.push({type:"text_end",contentIndex});
}
async function count(adapter) {
    const sets = new WeakSet(), maps = new WeakSet();
    const stats={sets:0,maps:0,lookups:0,writes:0,deletes:0}, cleanup=[];
    for (const [ctor,ops,seen,key] of [[Map,["get","set","delete"],maps,"maps"],[Set,["has","add"],sets,"sets"]]) {
        for (const op of ops) {
            const original = ctor.prototype[op];
            ctor.prototype[op] = function(id,value) {
                if (typeof id==="string" && id.startsWith("pi-probe:")) {
                    if (!seen.has(this)) { seen.add(this); stats[key]++; }
                    stats[op==="delete"?"deletes":op==="get"||op==="has"?"lookups":"writes"]++;
                }
                return original.call(this,id,value);
            };
            cleanup.push(()=>ctor.prototype[op]=original);
        }
    }
    try { return {stats,output:await adapter(many)}; }
    finally { for (const fn of cleanup) fn(); }
}
const a=await count(before), b=await count(after);
assert.deepEqual(a.output,b.output);
assert.equal(a.output.length,4096);
assert.deepEqual(a.stats,{sets:1,maps:1,lookups:10240,writes:4096,deletes:4096});
assert.deepEqual(b.stats,{sets:0,maps:1,lookups:8192,writes:4096,deletes:0});
assert.equal(network,0);
console.log(JSON.stringify({instrumented:many.length,output:a.output.length,before:a.stats,after:b.stats,network}));
