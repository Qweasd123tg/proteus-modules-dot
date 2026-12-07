export default function setup(hooks) {
  hooks.on("before_stop", async (event, ctx) => {
    if (event.attempt !== 0 || !ctx.attribution.agent?.turn_id) throw Error("unexpected attempt");
    const repeat = hooks.config.mode === "allow";
    for (const suffix of repeat ? ["first", "again"] : ["first"]) {
      const id = "test-checkpoint-" + suffix;
      const result = await ctx.executeTool({
        id, name: "fixture_git_checkpoint", surface: "function", raw_arguments: null, args: {},
      });
      if (result.call_id !== id) throw Error("mismatched response");
      if (result.ok !== repeat) throw Error("unexpected tool outcome: " + result.error);
    }
    return {action: "continue"};
  });
}
