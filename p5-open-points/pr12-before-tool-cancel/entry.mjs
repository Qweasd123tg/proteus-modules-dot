import fs from "node:fs";
import path from "node:path";
import { setTimeout as delay } from "node:timers/promises";
export default function setup(hooks) {
  const tag = hooks.config.tag;
  if (tag !== "first" && tag !== "second") throw Error("unexpected tag");
  hooks.on("before_tool", async (ev, ctx) => {
    if (ev.call.name !== "marker") throw Error("unexpected tool");
    fs.appendFileSync(path.join(ctx.cwd,"markers"), tag+"\n");
    if (tag === "first" && fs.existsSync(path.join(ctx.cwd,"hold"))) {
      await delay(20000, undefined, {signal:ctx.signal});
      throw Error("fixture barrier expired without cancellation");
    }
  });
}
