// Exercise the stock JSON-line broker and the two patched worker entrypoints.
// Only export factories (which normally import upstream npm packages) are
// replaced by an observing hook. This is NOT a Pi/OpenCode compaction run.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const root = resolve(process.argv[2] || ".");
const feature = "hook_shared_context_messages_v1";
const asUrl = text => "data:text/javascript;base64," + Buffer.from(text).toString("base64");
const fake = asUrl(`
export const createPiToolsExport = () => { throw Error("Tool factory must not be invoked"); };
function observe(binding) {
  return {manifest:{ slot: binding.slot,module_id:binding.module_id,contract_version:binding.contract_version,
     composition:binding.composition, module_features:[],config_schema:null},
    invoke(method, p) {
      const { input, output } = p.event;
      if (Object.hasOwn(p, "reuse_input_messages")) throw Error("leaked wire marker");
      const before = output.messages[0]?.parts[0]?.text;
      output.messages[0].parts[0].text = "private mutation";
      return { original:input.messages[0].parts[0].text, candidate:before, template:input.request.messages,
               changed:output.changed, method };
    }};
}
export const createJsonLineExport = observe;
export const createCompactionExport = observe;
`);
const pi = pathToFileURL(resolve(root,"tool/pi-tools/worker.mjs")).href;
const oc = pathToFileURL(resolve(root,"workflow/opencode-runtime/worker.mjs")).href;
const preload = asUrl(`
import { registerHooks } from "node:module";
registerHooks({resolve(name, context, next){
  if ((context.parentURL === ${JSON.stringify(pi)} && ["./adapter.mjs", "../../workflow/pi-runtime/exports.mjs"].includes(name)) ||
      (context.parentURL === ${JSON.stringify(oc)} && name === "./compaction.mjs")) return {url:${JSON.stringify(fake)},shortCircuit:true};
  return next(name,context);
}});
`);
const results = [];
for (const [entry, id] of [["tool/pi-tools/worker.mjs","pi_compact"],["workflow/opencode-runtime/worker.mjs","opencode_compact"]]) {
    for (const enabled of [false,true]) {
        const binding = {slot:"hook", module_id:id, contract_version:"v8", composition:"ordered_many",module_config:{},
            host_features:enabled ? [feature] : []};
        const frames = [{jsonrpc:"2.0", id:"h:1:0", method:"initialize",
            params:{protocol_version:"v3", component_id:"fixture",exports:[binding]}}];
        const row = text => ({id:"r",parts:[{text}]});
        for (const [i, mode] of ["legacy","shared","priorChange","badChange"].entries()) {
            const key = "h:1:" + (i+1), compact = ["shared","badChange"].includes(mode), changed = ["priorChange","badChange"].includes(mode);
            const params = { event: { event:"before_context", input:{messages:[row("original")],request:{messages:["distinct template"]}},
                output:{changed,messages:compact ? [] : [row(changed ? "old candidate" : "original")]} } };
            if (compact) params.reuse_input_messages = true;
            frames.push({jsonrpc:"2.0",id:key,method:"hook.invoke",params:{export:{slot:"hook",module_id:id},
                lineage:{root_invocation_id:key,parent_invocation_id:null,depth:0},params}});
        }
        const r=spawnSync(process.execPath,["--import",preload,resolve(root,entry)],{
            encoding:"utf8",input:frames.map(x=>JSON.stringify(x)).join("\n")+"\n",timeout:5000});
        assert.equal(r.status,0,r.stderr);
        const responses=new Map(r.stdout.trim().split("\n").map(line=>{const f=JSON.parse(line);return [f.id,f]}));
        assert.equal(responses.size,5);
        assert.deepEqual(responses.get("h:1:0").result.exports[0].module_features,binding.host_features);
        const ordinary={original:"original",candidate:"original",template:["distinct template"],changed:false,method:"hook.invoke"};
        assert.deepEqual(responses.get("h:1:1").result,ordinary);
        if (enabled) assert.deepEqual(responses.get("h:1:2").result,ordinary);
        else assert.match(responses.get("h:1:2").error.message,/unnegotiated/);
        assert.deepEqual(responses.get("h:1:3").result,{...ordinary,candidate:"old candidate",changed:true});
        assert.match(responses.get("h:1:4").error.message,/reuse_input_messages/);
        results.push({entry,id,feature_offered:enabled,wire_invocations:4});
    }
}
console.log(JSON.stringify({observed:results,scope:"real entrypoints and JSON-line broker; observing export doubles, no compaction, Core or model"},null,2));
