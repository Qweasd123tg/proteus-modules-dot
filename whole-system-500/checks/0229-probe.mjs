import assert from "node:assert/strict"; import {createHash,randomUUID} from "node:crypto";

// Keep the two established UUID layouts: context keeps six bits of byte 8,
// synthetic instructions keep four. The source key belongs to the caller.
function projectionId(key, mask) {
    const bytes = createHash("sha256").update(key).digest();
    bytes[6] = (bytes[6] & 0x0f) | 0x50;
    bytes[8] = (bytes[8] & mask) | 0x80;
    const hex = bytes.toString("hex", 0, 16);
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

const contextId = key => projectionId(key, 0x3f);
const instructionId = key => projectionId(key, 0x0f);

// The SDK gets a fresh identity, not the host's entire model selection.
const nativeModelRef = ref => ({ providerID: ref.provider, id: ref.model });

// Only for the native step and retry policy, never for the provider's cache key.
const stepSessionId = runtime => runtime.conversation?.session_id ?? runtime.execution_id;


// Reserve message identity before the effect; the workflow owns argument repair and dispatch.
function reserveToolResult(call_id, execution_call) {
    return { call_id, execution_call, message_id: randomUUID(), part_id: randomUUID() };
}

function appendToolResult(messages, progress, binding, result) {
    const message = canonical("Tool", { ToolResult: { result } }, "tool", binding);
    messages.push(message);
    progress.new_messages.push(message);
}

// A context projection is request-only; do not turn it into conversation history.
function part(part_id, provenance, scope, payload) {
    return { part_id, provenance, scope, payload };
}

const conversationPart = (part_id, provenance, payload) =>
    part(part_id, provenance, "conversation", payload);

const requestContextPart = (part_id, payload) =>
    part(part_id, "context_builder", "request", payload);

// Instructions synthesized from a native system prompt share one canonical rank.
const NATIVE_SYSTEM_PRIORITY = 100;
function nativeSystemInstruction(text) {
    return { kind: "System", text, priority: NATIVE_SYSTEM_PRIORITY };
}

function canonicalMessage(id, role, parts) {
    return { id, role, phase: null, parts, name: null,
        tool_call_id: parts[0]?.payload.ToolResult?.result.call_id ?? null, metadata: null };
}

function canonical(role, payload, provenance, binding) {
    return canonicalMessage(binding?.message_id ?? randomUUID(), role,
        [conversationPart(binding?.part_id ?? randomUUID(), provenance, payload)]);
}

function beforeModelTools(task, phase) {
    return {
        request: {
            task,
            cwd: task.cwd,
            query: null,
            max_tools: null,
            reason: "before_model_request",
            phase,
        },
    };
}

// Construct the replacement only. Each workflow owns its checkpoint and ACK policy.
function preparedHistory(progress, messages, output, reason) {
    const report = {
        changed: true,
        user_message_replacements: output.user_message_replacements,
        reason,
        input_messages: messages.length,
        output_messages: output.messages.length,
        original_token_estimate: output.original_token_estimate,
        output_token_estimate: output.token_estimate,
        trigger_tokens: output.trigger_tokens,
        summary_source: output.summary_source,
        skipped_reason: output.skipped_reason,
        summary: output.summary,
        metadata: output.metadata,
    };
    return {
        new_messages: [],
        history_replacement: output.messages,
        compactions: [...progress.compactions, report],
    };
}


const KEY = "opencode/synthetic";
const PROJECTED = "opencode/instruction_projection";

function collectInstructionEvents(message, events) {
    if (message.metadata?.[PROJECTED]) {
        events.push(message.metadata[PROJECTED]);
        return;
    }
    for (const event of message.metadata?.[KEY] ?? []) events.push(event);
    collectToolInstructions(message, events);
}

function collectToolInstructions(message, events) {
    message.parts.forEach(part => {
        const records = part.payload.ToolResult?.result.metadata?.[KEY];
        // Match the one-level flatMap of ToolResult records, including sparse arrays.
        if (Array.isArray(records)) {
            for (let i = 0, length = records.length; i < length; i++)
                if (i in records) events.push(records[i]);
        } else if (records != null) events.push(records);
    });
}

// Checkpoints retain original records, never the temporary request projection.
function checkpointInstructions(messages) {
    const events = [];
    messages.forEach(message => {
        const records = message.metadata?.[KEY];
        if (records != null) {
            // Keep the original spread diagnostic for non-array metadata.
            const outer = Array.isArray(records) ? records : [...(message.metadata?.[KEY] ?? [])];
            for (const event of outer) events.push(event);
        }
        collectToolInstructions(message, events);
    });
    return events.length ? { [KEY]: events } : null;
}

// Canonical metadata is the only persisted instruction state. Native
// SessionInstructions uses these same synthetic records for path deduplication.
function instructionEvents(messages = []) {
    const events = [];
    messages.forEach(message => collectInstructionEvents(message, events));
    return events;
}

function projectInstructions(messages, model) {
    // Rebuild the derived projection so a repeated BeforeModel is idempotent.
    const source = messages.filter(message => !message.metadata?.[PROJECTED]);
    const seen = new Set();
    let insertions;
    const events = [];
    for (let i = 0; i < source.length; i++) {
        const message = source[i];
        events.length = 0;
        collectInstructionEvents(message, events);
        for (const [index, event] of events.entries()) {
            const paths = event.metadata?.instruction?.paths ?? [];
            if (paths.every(path => seen.has(path))) continue;
            for (const path of paths) seen.add(path);
            const id = instructionId(`${message.id}:${index}:opencode-instructions`);
            const [native] = toLLMMessages([{ ...event, id }], nativeModelRef(model));
            (insertions ??= []).push([i + 1, {
                id, role: "User", phase: null, name: null, tool_call_id: null,
                parts: native.content.map((part, partIndex) => {
                    if (part.type !== "text") throw new Error("Unexpected native synthetic instruction content");
                    return requestContextPart(instructionId(`${id}:${partIndex}`), { Text: { text: part.text } });
                }),
                metadata: { [PROJECTED]: event },
            }]);
        }
    }
    if (!insertions) return source;

    // Expand the fresh filtered array from the tail so each range moves at most once.
    let end = source.length;
    let write = end + insertions.length;
    source.length = write;
    for (let i = insertions.length - 1; i >= 0; i--) {
        const [after, projected] = insertions[i];
        if (after < end) {
            write -= end - after;
            source.copyWithin(write, after, end);
        }
        source[--write] = projected;
        end = after;
    }
    return source;
}

function projectInstructionsAfter(messages, model) {
    // Rebuild the derived projection so a repeated BeforeModel is idempotent.
    const source = [];
    const seen = new Set();
    const events = [];
    const eligible = message => !message.metadata?.[PROJECTED];
    // Preserve top-level shape errors before translating any event.
    if (!Array.isArray(messages) || messages.some(message => message == null)) {
        return messages.filter(eligible);
    }
    const append = message => {
        if (!eligible(message)) return;
        source.push(message);
        events.length = 0;
        collectInstructionEvents(message, events);
        for (const [index, event] of events.entries()) {
            const paths = event.metadata?.instruction?.paths ?? [];
            if (paths.every(path => seen.has(path))) continue;
            for (const path of paths) seen.add(path);
            const id = instructionId(`${message.id}:${index}:opencode-instructions`);
            const [native] = toLLMMessages([{ ...event, id }], nativeModelRef(model));
            source.push({
                id, role: "User", phase: null, name: null, tool_call_id: null,
                parts: native.content.map((part, partIndex) => {
                    if (part.type !== "text") throw new Error("Unexpected native synthetic instruction content");
                    return requestContextPart(instructionId(`${id}:${partIndex}`), { Text: { text: part.text } });
                }),
                metadata: { [PROJECTED]: event },
            });
        }
    };
    messages.forEach(append);
    return source;
}

function projectInstructionsNoCatch(messages, model) {
    // Rebuild the derived projection so a repeated BeforeModel is idempotent.
    const source = [];
    const seen = new Set();
    const events = [];
    const eligible = message => !message.metadata?.[PROJECTED];
    const append = message => {
        if (!eligible(message)) return;
        source.push(message);
        events.length = 0;
        collectInstructionEvents(message, events);
        for (const [index, event] of events.entries()) {
            const paths = event.metadata?.instruction?.paths ?? [];
            if (paths.every(path => seen.has(path))) continue;
            for (const path of paths) seen.add(path);
            const id = instructionId(`${message.id}:${index}:opencode-instructions`);
            const [native] = toLLMMessages([{ ...event, id }], nativeModelRef(model));
            source.push({
                id, role: "User", phase: null, name: null, tool_call_id: null,
                parts: native.content.map((part, partIndex) => {
                    if (part.type !== "text") throw new Error("Unexpected native synthetic instruction content");
                    return requestContextPart(instructionId(`${id}:${partIndex}`), { Text: { text: part.text } });
                }),
                metadata: { [PROJECTED]: event },
            });
        }
    };
    messages.forEach(append);
    return source;
}


const conversion = [];
function toLLMMessages(items, model) {
    return items.map(item => {
        conversion.push([item.id,model.providerID,model.id,item.text]);
        if (item.fail) throw new RangeError("fixture conversion error");
        return {content: item.nonText
            ? [{type:"fixture_image",text:item.text}]
            : item.fragments ? item.fragments.map(text=>({type:"text",text}))
            : [{type:"text",text:item.text}]};
    });
}
const model = {provider:"test",model:"fake"};
const rec = (text,paths,extra={}) => ({type:"synthetic",text,metadata:{instruction:{paths}},...extra});
const msg = (id, top=undefined, parts=[]) => ({id,role:"Tool",metadata:top===undefined?null:{[KEY]:top},parts});
const tool = records => ({payload:{ToolResult:{result:{metadata:{[KEY]:records}}}}});
const marker = rec("old derived",["previous"]);
const omitted = {id:"omitted",role:"User",parts:[],metadata:{[PROJECTED]:marker}};
function run(fn,messages) {
    conversion.length=0;
    try {
        const output=fn(messages,model);
        return {ok:true,output,trace:conversion.slice()};
    } catch(error) {
        return {ok:false,error:[error.name,error.message],trace:conversion.slice()};
    }
}
let valid=0, malformed=0, rows=0, traces=0, skipped=0, identities=0;
function test(m) {
    const trace = JSON.stringify(m);
    const a=run(projectInstructions,m);
    const b=run(projectInstructionsAfter,m);
    assert.equal(a.ok,b.ok);
    if(a.ok){
        assert.equal(JSON.stringify(a.output), JSON.stringify(b.output));
        assert.deepEqual(a.trace,b.trace);
        const source = m.filter(x=>!x.metadata?.[PROJECTED]);
        const decoded = b.output.filter(x=>!x.metadata?.[PROJECTED]);
        assert.equal(decoded.length,source.length);
        decoded.forEach((v,i)=>assert.equal(v,source[i]));
        assert.equal(JSON.stringify(projectInstructionsAfter(b.output, model)),JSON.stringify(b.output));
        rows+=b.output.length; traces+=b.trace.length; identities+=decoded.length; valid++;
    } else {
        assert.deepEqual(a.error,b.error);
        assert.deepEqual(a.trace,b.trace);
        malformed++;
    }
    assert.equal(JSON.stringify(m),trace);
}
const raw=[msg("user2",[rec("Scoped",["AGENTS.md"])])];
test(raw);
assert.equal(projectInstructionsAfter(raw,model)[1].id,"4e4735c1-774a-5ad4-854a-b698f461af76");
test([]); test([omitted]); test([msg("a"),omitted,msg("x",null)]);
const sparse=[]; sparse[1]=msg("a",[rec("there",["a","x"])]); sparse[20]=msg("b",undefined,[tool([rec("sparse-1",["y"]),,rec("sparse-2",["z"])])]); test(sparse);
for (let mask=0;mask<512;mask++) {
    const m=[];
    for (let j=0;j<1+(mask%17);j++) {
        if ((mask>>2)+j===22) m.push(omitted);
        const p="k/"+((mask+j*3)%7);
        const events = (mask>>j)&1 ? [rec("α"+j,[p]),rec("same key",[p]),rec("multi",["x"+j,p],{fragments:["a","b",""]})] : [];
        const parts = j%3===0 ? [tool(rec("single",["u"+j]))] :
            [tool([rec("previous",[p]),rec("new",["r"+j])])];
        m.push(msg("m-"+j,events,parts));
    }
    test(JSON.parse(JSON.stringify(m)));
}
for (const k of [null,undefined,0,"no array",{},[null],[undefined]]) test(k);
const badParts=[
    msg("noniterable",17),
    msg("bad-path",[rec("bad","no .every")]),
    msg("bad-event",[null]),
    msg("nontext",[rec("img",["new"],{nonText:true})]),
    msg("conversion",[rec("throws",["new"],{fail:true})]),
];
for (const bad of badParts) {
    test([bad]); test([msg("good",[rec("good",["good"])]),bad]);
    test([bad,null]); test([null,bad]); test([msg("good",[rec("good",["good"])]),bad,null]);
}
const clash=[badParts[3],null];
assert.notDeepEqual(run(projectInstructions,clash).error,run(projectInstructionsNoCatch,clash).error);
const timer=performance.now();
test(Array.from({length:50000},(_,i)=>msg("large-"+i,i%11===0?[rec("large "+i,["unique/"+i])]:[])));
console.log(JSON.stringify({valid,malformed,rows,traces,identities,invalidTopLevelDeferredErrors:skipped,largeFixtureWallMs:Math.round(performance.now()-timer)}));
