# Core: release validated usage before reading cached history bodies

Exact source: Proteus-harness/Proteus-core `339d1582ac9b197b5c83e000545daf628b0e1bef`. Apply from Core using `git apply --check candidate.patch && git apply candidate.patch`. There is no cache/schema/wire change.

Cached conversation and transcript reads used to keep the complete owned usage report alive through every cached page, though the final identity check needs only its session ID. Fully deserialize and verify the same header first, save the checked usage ID, and drop the report through the existing `Header::with_usage`. The production reader callback only receives `CheckedHeader<()>`. The test-only full model still gets its usage report and shares the final proof with production. Both source checks and typed page validations retain their order.

The named history summary now uses the same checked transcript-section extraction as the direct named transcript read. The summary retains neither usage nor the tool map and unrelated page indexes while visiting transcript pages. It still validates every row including an erroneous late page. This completes paths left after earlier dropping of unused headers before paged reads; it does not affect /usage, cache writes, startup reading of a saved tail, or cache-miss fallback.

## Evidence

`run.sh` compiles the exact owner/candidate read functions, full page/pack implementations, matches checks, preview and count serialization, with the actual production DTO/hash crate. Store queries operate on an inert `Value` fixture. Sixteen native component tests passed (three targeted; 13 existing helper tests). 145 before/after cases matched byte-for-byte, including ordered store operations and no writes, early or late source changes, foreign/malformed usage and corrupt transcript/conversation pages. The test-only full result also checks that all usage rows remain available. No live provider, network, user sessions, full Core suite or Portable.

Synthetic fixture: 16,000 saved usage rows, 2,500 tool keys and 600 history rows each containing 4 KiB of extra text. Rust incremental live bytes at the first page-body request: conversation/transcript **5,045,871 → 419,823 B** (~4.41 MiB less); named summary **5,045,924 → 1,406 B** (~4.81 MiB less). The direct named transcript control stays **1,406 B**. From the first body request through completion the stage peak is **8,072,702 → 3,446,654 B** for conversation, **8,033,432 → 3,407,384 B** for transcript, and **5,373,319 → 328,801 B** for the named summary. Gross allocation and overall fixture peak are unchanged: cloning and decoding the synthetic header dominates the whole-period peak of ~38.14 MB. The patch shortens owner lifetimes after header validation, not the header decode cost; no PSS or end-to-end latency claim.

SHA-256 of the patch: `4feadc4f10142d27ff21f130f65f497dad3e66d4806d695d77dbd83318ee6b65`. Exact standalone resulting tree `10145ef975a2a92168b8ab96f44dbc4170e4d712`; applied strictly against the supplied B141 exact Core queue in both orders with identical resulting tree `16468546e23609d389c5f08f07614d24afae2584`.

Применение: git am 0001-core-drop-usage-before-history.patch
База: 339d1582ac9b197b5c83e000545daf628b0e1bef
Коммит: 0c5e0daa8805f86da5cbae47a7a909672fa31d75
Дерево: 10145ef975a2a92168b8ab96f44dbc4170e4d712
Компонент комплекта: core
