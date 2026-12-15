import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { deepStrictEqual, notStrictEqual, strictEqual } from "node:assert";
import { createHash } from "node:crypto";

const [tag, baseline, altered] = process.argv.slice(2);
const sdk = "installed/latest/share/pi-runtime/tool/pi-tools/node_modules/@earendil-works/pi-coding-agent/dist/core/messages.js";
const { convertToLlm } = await import(pathToFileURL(resolve(sdk)).href);
function load(side) {
    const src = readFileSync(resolve(side, "workflow/pi-runtime/loop.mjs"), "utf-8");
    const a = src.indexOf("function convertWorkflowMessages(");
    if (a === -1) return convertToLlm;
    const b = src.indexOf("function piRetryDelay(", a);
    return new Function("convertToLlm", src.slice(a, b) + "return convertWorkflowMessages;")(convertToLlm);
}
const before = load(baseline);
const after = load(altered);
const roleRow = (role, n) => Object.freeze({ role, content: [{ type: "text", text: `answer ${n} π 🚀` }], timestamp: n });
const names = ["system", "user", "assistant", "toolResult"];
const hash = createHash("sha256");
let normal = 0, fallback = 0, refused = 0, inputRows = 0;
function check(input, canBorrow) {
    const call = fn => {
        try { return { value: fn(input) }; }
        catch (error) { return { error: [error.name, error.message] }; }
    };
    const a = call(before), b = call(after), native = call(convertToLlm);
    deepStrictEqual(a,b);
    if (canBorrow) {
        notStrictEqual(a.value,input);
        strictEqual(b.value,input);
        normal++; inputRows+=input.length;
    } else {
        notStrictEqual(b.value,input);
        if (b.error) refused++;
        fallback++;
    }
    if (!b.error && !canBorrow) deepStrictEqual(native,b);
    hash.update(JSON.stringify(b)+"\n");
}
check([],true);
for (let i = 0; i < 1024; i++) check(Object.freeze(Array.from({length:5}, (_,j) => roleRow(names[(i>>(2*j))&3], j))), true);
const legacy = [
    {role:"custom",content:"original working context",timestamp:10},
    {role:"custom",content:[{type:"text",text:"native text"}],timestamp:11},
    {role:"branchSummary",summary:"earlier branch",timestamp:12},
    {role:"compactionSummary",summary:"prior plan",timestamp:13},
    {role:"bashExecution",command:"echo never-run",output:"fixture",timestamp:14,exitCode:2,cancelled:true,truncated:true,fullOutputPath:"/test"},
    {role:"bashExecution",command:"echo never-run",output:"omit me",excludeFromContext:true},
    {role:"unknown",content:"omit me"},
];
for (let i = 0; i < 1024; i++) {
    const row = roleRow(names[i&3],i);
    const next = roleRow(names[(i>>2)&3],i+1);
    const odd = legacy[i%legacy.length];
    check(i%2?[row,odd,next]:[odd,row,next],false);
}
class Extended extends Array {}
check(Extended.of(roleRow("assistant",1)),false);
check([,roleRow("assistant",2)],false);
check([roleRow("assistant",3),,],false);
check([undefined],false);
check([null],false);
check(null,false);
strictEqual(normal,1025); strictEqual(fallback,1030);strictEqual(refused,3);strictEqual(inputRows,5120);
console.log(tag,normal,fallback,refused,inputRows,hash.digest("hex"));
