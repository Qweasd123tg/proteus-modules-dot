# W328 Model: Anthropic keeps the leading instruction buffer

**Ready for Modules review.** Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`; Dot `e6f6dff5b27e5167ed02e16bc9368ebc0e4de953`. Two adapter files only: `model/model-pack/src/adapters/{anthropic/request,context_render}.rs`. The ordinary coding workflow starts with a system block at priority 100 and may add developer/intent/tool blocks at 95, 90 and 80. Previously Anthropic reused the first string only for a singleton (#0774). With more blocks, the borrowed formatter allocated the entire prefix while the original strings remained live. This is not #1560's retained-user context projection.

The consuming formatter reuses the first visible buffer for ordered input, reserves space for the exact remainder and trims excess capacity. Unordered input still sorts references stably, not the larger owned records. Both paths share blank filtering, priority and joining. Legacy system parts retain their semantics, including empty leading/trailing parts. No config, provider API, storage or instruction content changes.

**Verification.** Forward and reverse git application on main and the relevant stack (#1441, #1448, #1482, #1530). Each of the four isolated native builds passed **6/6** (4 original tests + 2 probes), using pinned adapter source, cached contracts and a local prompt-cache configuration fixture. Each build compared the complete serialized request with an independent reference across **39,060** cases: 0–5 blocks, equal and mixed priorities, blank/Unicode/escaped text, five legacy-system shapes, cache off/on. The borrowed projection was checked in each case too. A second isolated run used the original Anthropic cache configuration and **22/22** existing project tests per version and base (including the earlier four, so 24 unique checks with the probes). This covers priority/files, canonical and legacy separators, prompt-cache placement, same-role merging, images, reasoning and rejected tool shapes. No live provider or full workspace build.

**Synthetic extra peak live Rust bytes above the prepared request**, identical results on both bases:

| Shape | Building JSON, before → after | Including serialization, both |
|---|---:|---:|
| 32 KiB + three short blocks, 100/95/90/80 | 34,326 → 2,760 | 68,630 |
| 1 MiB + short block | 1,050,120 → 2,820 | 2,100,306 |
| Two equal-priority 1 MiB blocks | 2,098,691 → 1,050,115 | 2,100,306 |
| 1 MiB + short block + 1 MiB legacy system | 2,098,634 → 1,049,989 | 2,100,148 |
| Unordered 8,192 one-byte blocks | 132,609 → 132,609 | 132,609 |

The first draft sorted owned records and doubled temporary space on the 8,192-block control; it was rejected. The final patch keeps that case unchanged. A growing String can still move during reallocation: requested byte totals need not drop. With `serde_json::to_vec` included the wire buffer dominated all ten measured cases. This is a phase-local lifetime reduction, not a claim of lower end-to-end PSS, transport time or cold history usage.

Local reproduction: `python3 -B run.py` and `python3 -B verify.py` use the pinned Git trees, cached test dependencies and allocator fixture. See `probe.rs`, `results.json` and per-build logs. No binaries retained; no upstream writes.
