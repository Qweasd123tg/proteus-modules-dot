# W278: keep only the requested history result through the final source check

**Candidate:** `ready.patch`, SHA256 `3984c866ebce9228e8a689e44df47e38ed18e0c560f03abdd12ef95c50f44a82`. Applies directly to Core `1f2dd17e279212ecd23acd61732758c390b496b8` (git apply --check on exact source, no prerequisite). Dot reference `d7be6d5a4bfbb6fedc4bbd7c7dbe0158dbe540d8`; not W277 #1398: this is the HTTP/history **rendered repair result** during the **last** fingerprint check, not the independent usage reader during publish. One file, 26 insertions / 20 deletions. No public API, permission, redaction, journal format, artifact or broker change.

When cached transcript pages cannot be used, Core renders a verified revision, tries to save its disposable index, then checks with storage that the source has not changed. Even a request for just 50 rows (or just the session preview and count) kept the *whole* rendered archive alive during this final storage round-trip. `rebuild_transcript` now takes a private infallible projector. It drops the irrelevant rows and passes only the page / summary through the existing final check. A caller that explicitly needs the complete archive keeps the identical full owner. Successful cache hits are unchanged and don't use this code. The full initial render and cache serialization still occur: no claim of a lower rendering/decoder peak.

For an out-of-range page, the projection carries None instead of immediately returning an error. The original order remains: initial named fingerprint check → repair → final fingerprint/check → revision availability → position error or answer. A changed source cannot surface an invalid-position error in place of the source error; no value escapes before validation. An eventually stale request may now compute the preview/window before returning that same error. Cache lookup, optional cache writes, strict source checks and fallback read are untouched.

**Native tests.** Two binaries compile **all four actual functions** from original vs candidate, the actual page range helper, the real AppTranscriptMessage/Page contracts and the real TextPreview. The source-reading/caching, render and storage backends are stand-ins, so this is not an HTTP or complete application run. At 0, 1, 2, 49, 50, 51 and 251 mixed rows, **1008/1008 paired outcomes identical**, including serialized SHA of full rows/summary/page or exact error string, whether reconstruction ran, and storage-check counts. Covered hits/misses, named/unnamed requests, edge/middle/out-of-bounds/max position, initial/final read failure, changed source, missing revision and failed repair. The most important combined cases preserve the final-storage error even with an invalid position.

**50k synthetic actual transcript DTOs** with 640 filler chars plus Unicode/row IDs, 18 fresh independent native processes, three per variant and operation. Counted allocator-requested bytes still alive at the *entrance to the final storage read* above the pre-render baseline. Also sampled one-process PSS there, without an allocator trim:

| Operation | Live requested bytes, before → after | One-process PSS, KiB, medians |
|---|---:|---:|
| Page of 50 | 60,376,390 → 60,385 | 61,534 → 34,942 |
| Count + preview | 60,376,390 → 168 | 61,537 → 35,018 |
| Return all (control) | 60,376,390 → 60,376,390 | 61,534 → 61,538 |

Three canonical output hashes matched across both implementations and across runs. These are **retention-window** results, not a saving guaranteed on a normal cold launch, nor a measure of Desktop/GPU, provider, whole-tree peak or RSS-to-heap equality. No change or speed claim for the general IPC `ReadRecords` parser; its guarded route remains research. No release rebuild or live model call.

Replay: `bash build.sh; ./original.bin small > original-small.jsonl; ./modified.bin small > modified-small.jsonl; python3 verify.py`. `verified.json` and `summary.txt` retain results and output digests. The test source and pinned helper code extraction are in harness.in / make.py. The local baseline DTOs and preview implementation are source-equivalent to this Core version.
