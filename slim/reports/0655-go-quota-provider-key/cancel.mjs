// Compare the two installed adapters with delayed cancellation, offline SDK outputs and stub fetch.
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';

const kind = process.argv[2];
assert.ok(['pi', 'opencode'].includes(kind));
const resetsAt = '2028-11-15T00:00:00.000Z';
const meter = { status: 'ok', percent: 4, resetsAt };
const body = { usage: { rolling: meter, weekly: meter, monthly: meter } };
Date.now = () => 1720000000000;
function at(ticks, action) {
    if (ticks === 0) action();
    else queueMicrotask(() => at(ticks - 1, action));
}

async function run(prefix) {
    const root = pathToFileURL(resolve(prefix, 'share/' + kind + '-runtime') + '/');
    const { modelExport } = await import(new URL('model/' + kind + '-provider/adapter.mjs', root));
    const pi = kind === 'pi';
    const sdk = pi ? (await import(new URL('tool/pi-tools/node_modules/@earendil-works/pi-coding-agent/dist/core/model-runtime.js', root))).ModelRuntime : null;
    const original = sdk?.create;
    const binding = {slot: 'model', module_id: pi ? 'pi_codex' : 'go', contract_version: 'v1',
        module_config: pi ? {implementation:'opencode-go'} : {provider:'opencode-go'}};
    const results = [];
    for (const choice of ['valid', 'null', 'empty', 'failure', 'cached', 'shared']) {
        for (let tick = 0; tick < 40; tick++) {
            const controller = new AbortController(), other = new AbortController();
            const events = [];
            let auth = 0;
            async function read(signal) {
                assert.ok([controller.signal, other.signal].includes(signal));
                auth++;
                if (choice === 'null') return undefined;
                if (choice === 'failure') throw Error('private-test-exception');
                const key = choice === 'empty' ? '' : 'fixture-dummy';
                return pi ? {auth: {apiKey: key}} : {type: 'key', key};
            }
            if (pi) sdk.create = async () => ({
                getAuth(id, opts) {
                    assert.equal(id, 'opencode-go');
                    return read(opts.signal);
                }
            });
            globalThis.fetch = async (url, {signal, headers}) => {
                assert.equal(headers.Authorization, 'Bearer fixture-dummy');
                const family = String(url).endsWith('/usage') ? 'usage' : 'budget';
                events.push(family);
                signal.addEventListener('abort', () => events.push('aborted:' + family), {once: true});
                return new Response(JSON.stringify(family === 'usage' ? body : []));
            };
            const provider = modelExport(binding, {runtime: {}, credential: read});
            const use = ctrl => provider.invoke('quota', null, {signal: ctrl.signal}).then(x => x.plan, e => e.message);
            if (choice === 'cached') assert.equal(await use(other), 'OpenCode Go');
            const first = use(controller);
            const shared = choice === 'shared' ? use(other) : null;
            at(tick, () => controller.abort(Error('cancel')));
            const pair = await Promise.all([first, shared]);
            await new Promise(r => setImmediate(r));
            if (choice === 'shared') assert.equal(pair[1], 'OpenCode Go');
            if (choice === 'failure') assert.ok(['cancel', 'OpenCode Go credentials unavailable'].includes(pair[0]));
            assert.ok(!JSON.stringify(pair).includes('fixture-'));
            results.push([choice, tick, auth, pair, events]);
        }
    }
    if (pi) sdk.create = original;
    return results;
}
const roots = process.argv.slice(3);
assert.ok(roots.length >= 2);
const ref = await run(roots[0]);
for (const prefix of roots.slice(1)) assert.deepEqual(await run(prefix), ref);
console.log(kind, roots.length, ref.length, createHash('sha256').update(JSON.stringify(ref)).digest('hex'));
