import assert from "node:assert/strict";
import { createHooks } from "./js-sdk/hooks.mjs";
import setup, { observedTurns } from "./observe.mjs";

const hooks = createHooks();
setup(hooks.api);
hooks.seal();
const abort = new AbortController();
const callback = () => { throw new Error("observer unexpectedly used a host callback"); };
for (const name of ["before_context", "turn_started", "turn_settled", "turn_started"]) {
  const actual = await hooks.invoke({
    event: { event: name }, attribution: {}, cwd: process.cwd(), conversation: {},
  }, abort.signal, callback);
  assert.deepEqual(actual, { result: { action: "continue" } });
}
assert.equal(observedTurns(), 2);
console.log("4 SDK dispatches, 2 observer calls, no host callbacks");
