// Offline compatibility oracle for the two historical UUID layouts.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
const target = resolve(process.argv[2],"share/opencode-runtime/workflow/opencode-runtime/projection-id.mjs");
const { contextId, instructionId } = await import(pathToFileURL(target));

function originalContext(key) {
    const bytes=createHash("sha256").update(key).digest();
    bytes[6]=(bytes[6]&15)|80;
    bytes[8]=(bytes[8]&63)|128;
    return bytes.subarray(0,16).toString("hex")
        .replace(/^(........)(....)(....)(....)(............)$/, "$1-$2-$3-$4-$5");
}
function originalInstruction(key) {
    const hex=createHash("sha256").update(key).digest("hex");
    return `${hex.slice(0,8)}-${hex.slice(8,12)}-5${hex.slice(13,16)}-8${hex.slice(17,20)}-${hex.slice(20,32)}`;
}
const digest=createHash("sha256"), bytes=new Set(), variants=new Set();
let n=0, different=0;
for(let i=0; i<8192; i++) {
    const anchor=["x", "", "山😀ё", "е\n\t/", "☃️", "u:7:opencode-instructions", "ab\0cd", "k".repeat(511)][i%8] + i;
    const ctx=anchor+"/opencode-context";
    const inst=anchor+":"+i+":opencode-instructions";
    for(const key of [ctx,ctx+i,inst,originalInstruction(inst)+":"+i]) {
        const c=contextId(key), s=instructionId(key);
        assert.equal(c,originalContext(key));
        assert.equal(s,originalInstruction(key));
        if(c!==s) different++;
        bytes.add(createHash("sha256").update(key).digest()[8]);
        variants.add(c[19]);
        assert.equal(s[19],"8");
        digest.update(c+s);
        n++;
    }
}
assert.equal(bytes.size,256);
assert.equal(variants.size,4);
console.log(JSON.stringify({keys:n,checks:n*2,different,byte8:bytes.size,sha256:digest.digest("hex")}));
