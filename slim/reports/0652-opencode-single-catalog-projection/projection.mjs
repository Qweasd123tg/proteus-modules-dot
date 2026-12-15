// Direct check against two installed adapters. This does not start an SDK or a provider.
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
async function load(prefix) {
    return import(pathToFileURL(resolve(prefix,'share/opencode-runtime/model/opencode-provider/catalog-presentation.mjs')));
}
const [a,b] = await Promise.all(process.argv.slice(2).map(load));
const result = createHash('sha256');
let count=0, own=0;
const options=[[],['none'],['low','high'],['high','high','none']];
for (const name of ['',null,undefined,'\n\u00a0\u0085',' Реальная модель 🦀 ']) {
    for (const enabled of [true, false]) for (const status of ['active','deprecated']) {
        for (const ids of options) for (const reasoningEffort of ['low','high','absent',null]) {
            const model = {id:'x',name,enabled,status,variants:ids.map(id=>({id})),settings:{reasoningEffort}};
            const actual = [model].map(b.catalogEntry)[0];
            assert.deepEqual(actual,a.catalogEntry(model));
            own++;
            for (const list of options) for (const def of ['none','high','missing',undefined]) {
                const effortModel={id:'x',name:'other',enabled:!enabled,status:status==='active'?'deprecated':'active',
                    variants:list.map(id=>({id})),settings:{reasoningEffort:def}};
                const previous={...a.catalogEntry(model),...a.reasoningFields(effortModel)};
                const next=b.catalogEntry(model,{effortModel});
                assert.equal(JSON.stringify(next),JSON.stringify(previous));
                assert.notEqual(next.reasoning_efforts, b.catalogEntry(model,{effortModel}).reasoning_efforts);
                result.update(JSON.stringify(next)+'\n');
                count++;
            }
        }
    }
}
console.log({own,count,sha256:result.digest('hex')});
