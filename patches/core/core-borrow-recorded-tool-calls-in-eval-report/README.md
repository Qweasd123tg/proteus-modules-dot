# Core: borrow recorded tool calls while building the eval report

Owner: Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`, `crates/proteus-core/src/core/eval_report.rs`. Queue preflight found B33's independent model-request byte-count hunk in this file. Strict co-application in both orders results in tree `c02a5c011eadc603d072d9ee8a526d2f234d660f` (`coapply.log`), and unstacked strict apply/rustfmt pass.

## Why

`eval report` owns the validated record vector until the report is complete. Nevertheless, its indexing pass deep-copies a tool call (including the entire arguments subtree) on the request and on any later permitted resolution. Reporting an effect then looks up the indexed call for changed-file paths. The old map kept one complete copy per call until report finalization, even after the corresponding result was recorded.

Store borrowed call and ID references and use them only while the report's journal vector is alive. Result fields, including the owned report and changed-path extraction, do not change. BTree comparisons still compare ID contents, not addresses; permissible resolutions still replace the indexed call, so a canonical hook's effective call wins over original input. Only reporting changes; validation, arguments passed to tools, authorization, and the journal/protocol are unchanged.

## Scope and proof

`run.sh` compiles the exact before/after source against warmed Cargo-selected Contracts, Journal Semantics, anyhow, serde_json and UUID crates. Storage is a local inert boundary: the compiled test feeds the real JournalProjection validator owned records rather than starting a storage worker. Three differential checks passed:
- Valid journal with real canonical hook argument rewrite, successful metadata/argument fallback, sorted/deduplicated patch paths, approval/denial counters, effect/result failure dedup, model usage, successful/failed/unfinished turn accounting. All report fields match.
- Invalid sequence still returns the exact same validation error before the report.
- Eight 512 KiB recorded write arguments in one validated journal with request/resolution/result phases. The exact report accumulator alone was instrumented after the journal was validated and while the same owned input vector was still live. No tool/model is called; fixture paths are never written.

| Additional report-accumulator heap | Before | After |
|---|---:|---:|
| Allocation/reallocation requests | 166 | 14 |
| Gross requested bytes | 8,398,165 | 1,077 |
| Peak outstanding bytes | 4,725,079 | 1,077 |
| Retained report heap | 285 | 285 |

This is around 4.5 MiB less temporary heap at that particular report stage, not whole-app PSS or a reduction in journal validation allocations. The real storage worker/session, CLI acceptance, complete workspace suite and Portable were not run.

Применение: git am 0001-core-borrow-recorded-tool-calls-in-eval-report.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 23db492a04005ce3005737799fc388ed00836dad
Дерево: 7c859a070841eaf90d908dcac1e9dd23305e51cf
