import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { appendFileSync } from "node:fs";
import { StringDecoder } from "node:string_decoder";
import { runComponent } from "./component.mjs";
import { sharedContextHook } from "./shared-context.mjs";

const seq = new Map();
let pending = "";
const decoder = new StringDecoder("utf8");
// Count exact UTF-8 bytes the process actually received. This independent
// observer deliberately parses another copy and makes no speed/RSS claim.
process.stdin.on("data", bytes => {
    pending += decoder.write(bytes);
    for (let upto; (upto = pending.indexOf("\n")) !== -1;) {
        const line = pending.slice(0, upto);
        pending = pending.slice(upto + 1);
        const f = JSON.parse(line);
        if (f.method === "hook.invoke" && f.params.export.module_id === "observe_ctx") {
            const raw = f.params.params;
            seq.set(f.id, {
                wire_frame_bytes: Buffer.byteLength(line) + 1,
                marker: Object.hasOwn(raw, "reuse_input_messages"),
                raw_output_rows: raw.event.output.messages.length,
            });
        }
    }
});

const digest = value => createHash("sha256").update(JSON.stringify(value)).digest("hex");

await runComponent(async binding => {
    const { slot, module_id, contract_version, composition, module_config } = binding;
    assert.equal(slot, "hook");
    assert.ok(["change_ctx", "observe_ctx"].includes(module_id));
    assert.equal(contract_version, "v8");
    const handler = {
        manifest: { slot, module_id, contract_version, composition, module_features: [], config_schema: null },
        invoke(method, p, invocation) {
            assert.equal(method, "hook.invoke");
            assert.equal(p.event.event, "before_context");
            const { input, output, target } = p.event;
            assert.ok(target);
            assert.equal(input.request, null);
            const reason = input.reason;
            if (module_id === "change_ctx") {
                assert.equal(output.changed, false);
                assert.deepEqual(output.messages, input.messages);
                if (reason === "changed") {
                    assert.equal(input.messages[0].role, "Assistant");
                    return { result: { action: "context_preparation", output: {
                        ...output, messages: input.messages.slice(1), changed: true, summary: "changed by preceding hook",
                    } } };
                }
                return { result: { action: "continue" } };
            }
            assert.ok(!Object.hasOwn(p, "reuse_input_messages"), "transport marker leaked");
            const envelope = seq.get(invocation.invocationId);
            assert.ok(envelope, "missing byte receipt");
            seq.delete(invocation.invocationId);
            const changed = reason === "changed";
            assert.equal(output.changed, changed);
            const wireShared = module_config.shared === true && reason === "equal";
            assert.equal(envelope.marker, wireShared);
            assert.equal(envelope.raw_output_rows, wireShared ? 0 : output.messages.length);
            assert.deepEqual(output.messages, changed ? input.messages.slice(1) : input.messages);
            const candidate_hash = digest(output);
            const source_hash = digest(input);
            if (output.messages.length) {
                const from = changed ? 1 : 0;
                const old = input.messages[from].parts[0].payload.Text.text;
                output.messages[0].parts[0].payload.Text.text = "local mutation";
                assert.equal(input.messages[from].parts[0].payload.Text.text, old);
            }
            appendFileSync(module_config.receipt, JSON.stringify({
                reason, ...envelope, source_rows: input.messages.length,
                candidate_rows: output.messages.length, source_hash, candidate_hash,
                revision: target.revision,
            }) + "\n");
            return { result: { action: "continue" } };
        },
    };
    return module_id === "observe_ctx" && module_config.shared ? sharedContextHook(binding, handler) : handler;
});
