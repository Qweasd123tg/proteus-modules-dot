import { Socket } from "node:net";
import { appendFileSync } from "node:fs";
import { registerHooks } from "node:module";
globalThis.fetch = Socket.prototype.connect = () => {
    appendFileSync("forbidden-network", "!");
    throw new Error("Unexpected network in local offline fixture");
};
globalThis.__recordRepairList = (tool, rows) => appendFileSync("repair-lists.jsonl",
    JSON.stringify([tool, rows.length, rows.find(spec => spec.id === tool)?.id ?? null]) + "\n");
registerHooks({
    load(url, ctx, next) {
        const response = next(url,ctx);
        if (!url.endsWith("/workflow/opencode-runtime/repair.mjs")) return response;
        const original = Buffer.from(response.source).toString();
        const marker = "    await Effect.runPromise";
        if (original.split(marker).length !== 2) throw new Error("Repair witness not applied");
        return { ...response, source: original.replace(marker, `
    const list = ctx.tool.list;
    ctx.tool.list = () => Effect.tap(list(), rows => Effect.sync(() => globalThis.__recordRepairList(event.tool, rows)));
` + marker) };
    },
});
