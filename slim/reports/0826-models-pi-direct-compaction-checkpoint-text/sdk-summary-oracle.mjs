import { strict as assert } from "node:assert";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [pristine, candidate] = process.argv.slice(2);
const base = resolve(pristine, "share/pi-runtime");
const actual = await import(pathToFileURL(resolve(base,
    "tool/pi-tools/node_modules/@earendil-works/pi-coding-agent/dist/core/messages.js")));
const { createCompactionSummaryMessage, convertToLlm, COMPACTION_SUMMARY_PREFIX: start, COMPACTION_SUMMARY_SUFFIX: end } = actual;
const wrapper = await readFile(resolve(candidate, "share/pi-runtime/workflow/pi-runtime/compaction.mjs"), "utf8");
assert.match(wrapper, /const text = COMPACTION_SUMMARY_PREFIX \+ summary\.summary \+ COMPACTION_SUMMARY_SUFFIX;/);
const digest = createHash("sha256");
const words = ["", " \n\r\t ", "итог 🧪", "<summary>plain</summary>", "\u0000", "運用", "<&>\r\n", "末"];
let comparisons = 0;
for (const w of words) for (const v of words) for (const repeat of [0, 1, 3, 100])
 for (const tokensBefore of [0, 1000, 1_050_000, 0xffff_ffff]) {
    const value = w.repeat(repeat) + v;
    const archived = convertToLlm([createCompactionSummaryMessage(value, tokensBefore, 0)])[0].content[0].text;
    const direct = start + value + end;
    assert.equal(direct, archived);
    assert.equal(Buffer.compare(Buffer.from(direct), Buffer.from(archived)), 0);
    digest.update(JSON.stringify([value, tokensBefore, archived]));
    comparisons++;
 }
console.log(pristine, candidate, comparisons, digest.digest("hex"));
