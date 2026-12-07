import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { runInNewContext } from "node:vm";

const root = process.argv[2];
assert.ok(root, "usage: node measure.mjs /path/to/exact-Modules");
const pins = {
  Pi: ["workflow/pi-runtime/loop.mjs", "437b2b3fb19fd512f4e2b42e3666f07f04c4d383"],
  OpenCode: ["workflow/opencode-runtime/workflow.mjs", "eba305c648090274ea0a02e2b70de68b81fbae56"],
};
const results = {};
for (const [name, [path, sha]] of Object.entries(pins)) {
  const bytes = readFileSync(join(root, path));
  assert.equal(createHash("sha1").update(`blob ${bytes.length}\0`).update(bytes).digest("hex"), sha);
  const text = bytes.toString("utf8");
  const start = text.lastIndexOf("const request = {", text.indexOf(name === "Pi"
    ? 'reason: "pi_before_sampling"' : 'reason: "opencode_before_sampling"'));
  const end = text.indexOf("\n", text.indexOf("};", start));
  assert.ok(start > 0 && end > start);
  const block = text.slice(start, end);
  const section = name === "Pi"
    ? text.match(/hostCall\("host\.context\.prepare", (\{\n\s+input: \{[\s\S]*?reason: "pi_before_sampling",\s+\},\s+\})\);/)?.[1]
    : text.match(/const input = (\{\n\s+messages,[\s\S]*?reason: "opencode_before_sampling",\s+\});/)?.[1];
  assert.ok(section);
  const source = block + "\n" + (name === "Pi" ? `(${section}).input` : `(${section})`);
  results[name] = [];
  for (const n of [5000, 50000]) {
    const uuid = (i) => "00000000-0000-4000-8000-" + i.toString(16).padStart(12, "0");
    const messages = Array.from({length:n}, (_, i) => ({
      id: uuid(i + 1), role: i % 2 ? "Assistant" : "User", phase:null,
      parts:[{part_id:uuid(i + n + 1), provenance:i % 2 ? "model" : "user",
        scope:"conversation", payload:{Text:{text:"synthetic fixture text ".repeat(4)}}}],
      name:null, tool_call_id:null, metadata:null,
    }));
    const ref = {provider:"fixture", model:"example"};
    const runtime = {model_ref:ref, instructions:[], reasoning:{effort:null, summary:false, budget_tokens:null},
      max_input_tokens:100000, conversation:null};
    const input = runInNewContext(source, {messages, runtime, prompt:"fixture", tools:[], specs:[], ref,
      model:{contextWindow:100000,maxTokens:4096}, selection:{tools:[]}, tokenEstimate:null},
      {timeout:1000});
    assert.equal(input.messages, messages);
    assert.equal(input.request.messages, messages);
    const paramBytes = (replacement) => Buffer.byteLength(JSON.stringify({input:replacement}));
    const liveShape = paramBytes(input);
    // Illustrative size floor only, NOT claimed behaviorally equivalent:
    // the unresolved public contract may require this second list for hooks.
    const single = paramBytes({...input,request:{...input.request,messages:[]}});
    results[name].push({messages:n, current_parameter_bytes:liveShape,
      without_repeated_list_bytes:single, repeated_list_bytes:liveShape-single});
  }
}
console.log(JSON.stringify({
  modules_tree_commit:"ecb475ea49769dac060123b209f2fa4f4916dc21",
  source_git_blobs:pins,
  scope:"exact input expressions, synthetic messages, UTF-8 JSON params, no IPC/runtime/no behavior change",
  results,
}, null, 2));
