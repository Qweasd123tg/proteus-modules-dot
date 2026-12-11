# W333 / Modules: retire source summaries while encoding a full catalog

One patch, Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`, no prerequisites. Dot inventory `21586a9762cf8467dc604a36a8b6eca991631712`; also applied and tested after #1409, #1529, #1563, #1567, #1579. SHA-256 `6483102d5e5957278a331630afe3b938acb8fecf51c3e22d4fbe13766e700bf9`.

**Target.** Full List and audit, not ListCandidates. The sender used to serialize the complete typed catalog while keeping every source preview, path and opaque session key alive. In `components/session-storage-module/src/display_reply.rs`, the same serializer emits the envelope and rows in order, dropping each summary's owned fields before encoding the next one. Exact output reserve, full ordered output, original input Vec backing until consumed. No changes to on-disk data, enumeration, locking, checks, cancellation, limits or protocol. Distinct from #1460 in Core HTTP. Core's `core/session_store/remote/catalog.rs` uses List for full catalogs and fallback; `cli_doctor/session_storage.rs` uses audit. The ordinary interactive display-tail route uses ListCandidates and is deliberately unchanged.

**Tests.** Rust 1.95.0, direct leaf build with existing release dependencies and both private features. Forward/reverse apply and rustfmt successful on clean and stacked source. Adapter suite plus external parity case: 6/6 clean and 9/9 stacked, both before and after. Per build: 262 arrays against DTO Value bytes, including omitted optionals, escaped Unicode, order and exact array capacity; 6 invalid UTF-8 path cases with matching errors. Existing SDK process tests 6/6 with candidate.

**Native evidence.** Alternating A/B in fresh SDK workers with the same compiled binary and a test-only old/new route. 104/104 complete stdio JSON-RPC frame pairs matched SHA-256 without normalization (64 List/audit, 40 control ListCandidates); both JSONL and SQLite, global/scoped, 0/1/64/500 separate sessions with one synthetic SDK-committed message each. Another 8/8 audit pairs at 5,000 sessions (2 committed plus 4,998 empty folders with synthetic metadata; all 5,000 IDs returned and the sum of counts was two). No real model or user data.

Median extra live Rust bytes above the typed result while building the SDK Value, four pairs each. Final live bytes and frame sizes unchanged. Paths measured as session directory lengths of 55 and 183 characters; stress path 187. Counts are **sessions**, not messages per chat.

| Full catalog | JSONL before → after | SQLite before → after |
|---|---:|---:|
| 64, short path | 155,534 → 124,916 | 155,598 → 124,980 |
| 500, short path | 1,210,654 → 968,140 | 1,211,154 → 968,640 |
| 500, long path | 1,466,654 → 872,844 | 1,467,154 → 873,344 |
| 5,000, audit | 14,500,750 → 8,721,858 | 14,505,750 → 8,726,858 |

No allocator improvement for zero or one session. Anonymous worker PSS at handoff of the completed Value: at 500 short 3,298 → 3,028 KiB JSONL, 3,294 → 3,022 KiB SQLite; at 5,000 audit 23,548 → 17,628 and 23,562 → 17,648 KiB.

**Countercheck and limits.** In the instrumented short-path run, sampling after frame consumption instead of at Value handoff reversed the sign: 2,066 → 3,004 KiB JSONL and 2,062 → 2,998 SQLite. Retested with the allocator counter and worker-side PSS instrumentation removed. 6 pairs × 2 backends × 2 path lengths × 8 consecutive full Lists = 192/192 additional identical frame pairs. Median anonymous PSS 12 ms after first List: short JSONL 3,270 → 3,000 KiB and SQLite 3,268 → 2,996; long JSONL 4,294 → 2,852 and SQLite 4,290 → 2,840. After the eighth List and a further 75 ms, respectively 2,062 → 2,064, 2,060 → 2,060, 2,978 → 2,980, 2,838 → 2,968 KiB. Some intervening short SQLite samples increased 120 KiB. This is a lower temporary sender peak, **not** a steady RAM, whole-app PSS or latency win. No Core, GUI or whole-workspace build.

**Rejected extension.** Applying this also to interactive ListCandidates cut temporary allocations but reliably added about 930 KiB after odd-numbered short-path refreshes at 500 sessions on both backends, even without allocation instrumentation. That variant is excluded; no allocator-specific workaround or magic count added.
