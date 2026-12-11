# W288: move owned Codex calls into the dispatch batch

Target: Proteus-harness/Proteus-modules, f01caab3a939fe7ba415e4a6e95f6d6478331cdb. The two production files are private coding-workflow internals. Preparation used to borrow the owned batch and make a second deep copy of each accepted, untransformed ToolCall (JSON arguments plus optional raw provider payload). It now consumes the batch. Only reported tool names remain separately until the existing checkpoint succeeds; that temporary names vector is a small tradeoff, not a free win on tiny rejected calls.

The original request's allowed-tool test still comes first. Conversion, errors, callback order, concurrency decision, original call stored in history, checkpoint before dispatch, and recording original names only after successful preparation are unchanged. No new tool is exposed. No commands, live models, external APIs, or user credentials were used in the experiment.

## Evidence

With cached release dependencies and the native coding-workflow test harness, stock, patched and stacked trees all passed 140/140 tests (139 existing plus the fixture). Strict apply on clean and stacked trees (#1421, #1428, W287), and reverse apply on the candidate passed. Separate allocator fixture: 216 isolated test processes, including 96 complete Codex workflow calls; successful, mixed, all-denied and failed-checkpoint paths. The model and read-only callbacks were inert. Successful runs checked persisted provider message shape, outputs, ordered names and actual dispatch; failed checkpoints did not dispatch. Three repetitions per cell. Baseline/after are medians, bytes; allocations are Rust allocator requests, not page-resident memory.

| Full accepted Codex workflow | Before | After |
|---|---:|---:|
| 1×64 KiB input, live heap above entry at first checkpoint | 941,909 | 809,747 |
| 1×2 MiB input, live heap above entry at first checkpoint | 29,384,533 | 25,189,139 |
| 1×2 MiB input, cumulative requested bytes in turn | 117,541,305 | 113,346,342 |
| 1×2 MiB input, allocation/reallocation requests | 790 | 784 |
| 1×2 MiB input, maximum live heap above entry in **whole turn** | 50,384,113 | 50,384,113 |
| 16×1 KiB input, live heap above entry at first checkpoint | 343,512 | 298,668 |

The inert fixture deliberately carries the same synthetic text in both parsed and raw provider payload. The 2 MiB result therefore removes about 4 MiB of overlapping live memory at checkpoint, not 4 MiB from application idle or the full successful turn peak. Without raw payload the difference depends on actual data. For a rejected 32-byte call total requested was 85,370 → 85,388 B, so not all counter values decrease. On checkpoint failure with 2 MiB input the measured whole-call extra peak fell 37,775,722 → 33,580,328 B. No timing, GPU, whole-app PSS, or real provider performance claims.

Artifacts: ready.patch SHA-256 526995b0bb441d53570744a4b4bf807940b37d11beb2b458ffb48e9d2e411cca; receipts.json 02f7e2a83e6501ab9010950cd2753b4b59b6cfc576ed88a7c64e9857b496f5c0. Exact native fixture, build helper and per-tree logs accompany this report.
