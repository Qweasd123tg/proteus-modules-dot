# ARCH166 / Models: one owner for shared workflow events

Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860`; Dot `53c69ee386c3ced9b27c2e58fbd845704d191d39`. No remote writes.

Pi and OpenCode both owned identical `TaskReceived`, `ContextBuilt`, `ModelResponseReceived` and `TurnFinished` wire payloads and local emission closures. Those four envelopes and their `host.events.emit` call now have one owner in `components/module-runtime-js/workflow-events.mjs`. Helpers synchronously forward the caller's existing host callback result without adding a promise/await or copying task/output values. Each workflow still emits at exactly its own existing call sites and owns context, model/tool selection, retries, checkpoints, permissions and cancellation; the later broker traversal optimization is unaffected. `ModelRequestPrepared` remains owned by the existing shared model-stream request helper.

Production **+20/−14 JS lines (+6)** and +607 installed JS bytes per package on both bases. No whole-app memory or latency claim.

## Two mutually exclusive tested artifacts

| Exact input | Patch and SHA-256 | Before → after |
|---|---|---|
| Clean Modules | [workflow-event-envelopes.patch](workflow-event-envelopes.patch), `eef7cf058270a31ae706bf16b7ea15c2215add07978aebd0ce6ca9fb18e1b07b` | `ad0bb0adfe25818db4d2ce3a698869889de3d700` → `f13cfa07b20f3a085a047f3d5d37393e87df297a` |
| [Full proved 143-patch Modules sequence](full-stack.tsv) | [workflow-event-envelopes-stack.patch](workflow-event-envelopes-stack.patch), `e4605f0b39f136ee085d628f580061cdd6f7b3ee9b1e4a907beb730b9531c368` | `ba33dc24a391ba5d69a0d07189738cad4a03972b` → `6b4a8500de324e80f8b2525e401778d2e57d7ea6` |

The variants differ in import and source context because the full stack includes the earlier #0770 native-instruction alternative and #0777 broker changes. Private Git indices checked strict apply, exact tested resulting tree, repeat-apply rejection and exact reverse. Do not apply both or assume an arbitrary partial stack.

## Evidence

- **157 tests pass on each stock side; 159 on each stacked side** (OpenCode model/worker 55 and workflow 45; Pi 57/59). Three identical no-portable-Core skips per side: model metadata/options/selection, quota identity/budget, and overflow acknowledgement plus one durable tool effect through cold resume. The first parallel run of the **unmodified** full stack had one Pi adapter timing-only failure, `wall_time_seconds` 0.1 vs 0 in the preexisting bash fixture. A controlled rerun with test concurrency 1, same fixtures and no source/test changes, passed all four sides with zero failures.
- [events-oracle.mjs](events-oracle.mjs): **80 exact direct A/B observations per base**, SHA-256 `9530519e7e925d8264ed9760fd997cb54797e3dde80a4611983f3782e9f402f6`. Pi Codex/Go and OpenCode Zen/Go. Callback shapes and phase order with immediate/thenable/native-Promise acknowledgements, synchronous or asynchronous refusal at every event boundary, malformed context, and cancellation before model response. Checks direct task/output identity and forwarding of the original acknowledgment promise.
- [mutate.py](mutate.py): **4/4** negative probes on each base (introducing an async promise layer, wrong context count, renamed finish field, cloned direct output). Only disposable scratch copies mutated.
- [broker-wire.py](broker-wire.py): actual installed OpenCode worker, local fake Core and Go/Zen fixture refs, **93** normalized frames (330,681 bytes), SHA-256 `cd240979171541c1d986a823f7f2538890b884b0058a4737870c695538b7c658`, exact across all four trees. Includes output/checkpoint/cancel cases and identical behavior of the earlier single-pass broker route on both stacked sides.
- [pi-workflow-wire.py](pi-workflow-wire.py): actual installed Pi worker and fake host boundaries, exact **94 frames per profile**, Codex 108,657 bytes `e1134266e092178e09de2036c1152e3c50441dbb53acbe7ccbde1bcd65a850c5`; Go 108,684 bytes `9046333b0e63db1630468be7a12c4f18405fa1fe36d349ac3409e30cfcd49259`. Ordered events, tool callback/checkpoint, model continuation and cancel while waiting for the fake model.
- Installed JS bytes verified against the exact tested Git indices. Node 24.24.0/Pi 1.5.2 and Node 24.12.0/OpenCode 2.0.22 with unchanged-lock offline SDK reuse (15,535 / 37,263 files verified by inode). No live providers, external API, actual Core/GUI or full portable release proof.
