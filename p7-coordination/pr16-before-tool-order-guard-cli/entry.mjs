import fs from "node:fs";
import path from "node:path";
export default function setup(hooks) {
  const mode=hooks.config.mode;
  if (!["canonicalize","unchanged"].includes(mode)) throw Error("fixture mode");
  hooks.on("before_tool", (event,ctx) => {
    const c=event.call;
    if(c.name!=="task" || c.args.agent_type!=="alpha" || !["amber","blue"].includes(c.args.prompt)) throw Error("unknown fixture call");
    const effective=mode==="canonicalize" && c.args.prompt==="amber"?"beta":"alpha";
    fs.appendFileSync(path.join(ctx.cwd,"temporal.jsonl"),JSON.stringify("hook:"+c.args.prompt)+"\n");
    fs.appendFileSync(path.join(ctx.cwd,"canonical.jsonl"),JSON.stringify({id:c.id,label:c.args.prompt,effective})+"\n");
    if(effective!=="alpha") return {action:"tool_arguments",args:{...c.args,agent_type:effective}};
  });
}
