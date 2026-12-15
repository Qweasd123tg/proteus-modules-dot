/** Verify the pinned SDK fallback and missing-schema paths without executing any tool. */
import { strictEqual, notStrictEqual, deepStrictEqual, throws } from "node:assert";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
const base = resolve("installed/latest/share/pi-runtime");
const pkg = resolve(base,"tool/pi-tools/node_modules/@earendil-works/pi-ai/dist/utils/validation.js");
const api = resolve(base,"tool/pi-tools/node_modules/@earendil-works/pi-ai/dist/index.js");
const fn=(await import(pathToFileURL(pkg).href)).validateToolArguments;
strictEqual(fn,(await import(pathToFileURL(api).href)).validateToolArguments);
const old=(await import(pathToFileURL(resolve(base,"workflow/pi-runtime/tool-arguments.mjs")).href)).executionCall;
const changed=resolve("installed/latestedit/share/pi-runtime/workflow/pi-runtime/tool-arguments.mjs");
const patch=(await import(pathToFileURL(changed).href)).executionCall;
const sample={ nested:{ x:"unchanged" } };
const real=structuredClone;
let count=0;
globalThis.structuredClone=(...args)=>{count++;return real(...args);};
try {
    const accepted=fn({parameters:{}},{name:"fixture",arguments:sample});
    strictEqual(count,1);
    notStrictEqual(accepted,sample);
    accepted.nested.x="edited after validation";
    strictEqual(sample.nested.x,"unchanged");
    console.log("empty schema: accepted only after one clone, nested input isolated");
    count=0;
    throws(()=>fn({parameters:{}},{
        name:"fixture",argumentsError:"synthetic invalid JSON",
        get arguments(){throw Error("unexpected argument access");}
    }),/synthetic invalid JSON/);
    strictEqual(count,0);
    console.log("argumentsError: refuses before reading or cloning input");
    for(const [shape,parameters] of [["missing",undefined],["null",null],["boolean-true",true],["boolean-false",false]]) {
        const def={name:"fixture",parameters};
        const input={ id:"fixture",name:def.name,args:sample,raw_arguments:'{"nested":{"x":"unchanged"}}',surface:"function" };
        count=0;const a=old(input,def);const prior=count;
        count=0;const b=patch(input,def);
        strictEqual(a,input); strictEqual(b,input);
        deepStrictEqual(sample,{nested:{x:"unchanged"}});
        strictEqual(prior,1); strictEqual(count,0);
        console.log(shape+": refuses schema; catch returns unchanged sampled call, 1 -> 0 clones");
    }
} finally {
    globalThis.structuredClone=real;
}
