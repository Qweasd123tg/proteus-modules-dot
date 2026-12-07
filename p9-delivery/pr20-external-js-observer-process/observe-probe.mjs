import { appendFileSync } from "node:fs";
import setup, { observedTurns } from "./observe.mjs";

// Only the test wrapper writes an invocation receipt to its disposable fixture.
export default function probe(hooks) {
  setup({
    on(event, handler) {
      hooks.on(event, async (...args) => {
        const previous = observedTurns();
        const result = await handler(...args);
        if (observedTurns() !== previous + 1) throw new Error("observer did not count once");
        appendFileSync(new URL("./observed.txt", import.meta.url), "turn_started\n");
        return result;
      });
    },
  });
}
