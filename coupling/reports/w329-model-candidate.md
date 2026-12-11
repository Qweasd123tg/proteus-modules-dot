# W329 Model: release Anthropic messages as reqwest encodes them

**Candidate for review; not an automatic integration recommendation.** Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`; Dot `78e5185c1c67a838149428ce92ae83a7bbf1aea8`. Production `model/model-pack/src/adapters/anthropic.rs` plus the permanent regression in `anthropic/transport_tests.rs`. This is outbound HTTP encoding after the #1566 instruction join, not #410's inbound response lifetime.

The client already dropped its JSON tree before sending. But the *entire* rendered conversation was still alive while reqwest built the byte buffer. The patch gives reqwest's synchronous `.json()` call a private single-use Serde adapter. It consumes the top-level fields, messages and individual content blocks during serialization. Serde still handles the JSON and escaping. Tools and opaque argument/schema contents use their normal Value serialization. No second traversal to estimate size, manual JSON, new dependency, network/proxy change, new transport limit or change to retry strategy.

**Compatibility boundary:** pinned reqwest 0.12.28 serializes once, then shares reusable bytes for retries. The transient adapter deliberately rejects a second serialization; do not use it with a two-pass serializer. Recheck this behavior when changing the HTTP library. The new permanent `prepared_request_reuses_identical_bytes_on_resend` sends the result of `prepare_request` and its retry clone to loopback in both modes, checking exact reference bytes and matching headers. Keep this and the existing large-system-prefix wire test mandatory on reqwest and serde_json upgrades. The private adapter adds 42 production lines. A fully recursive draft was rejected to avoid walking every nested tool field. A top-level-only draft retained all attachments in consecutive messages merged by the adapter.

**Priority decision.** Consider this if profiles regularly send multiple large images or documents and transient peaks matter. Defer it for a text-only, single-image or idle-memory target: small-string pages generally remain resident and the added single-pass contract is a real maintenance cost. Do not extrapolate the PNG result to all of Proteus.

Combined patch SHA-256 `28af62cded3915e72ee2dc5e5896ec708fd79d353aa0fd5724c25cc265163131`; the measured production-only diff is its exact prefix, SHA-256 `ed2b110cb2f68d8c0fef8584ac20f315af7b456348c3459cd4c4d4836814f16f`.

## Focused checks

- Clean forward and reverse Git application. The same file also tested with Dot #1424, #1441, #1448, #1482, #1530, #1550 and #1566 applied to the surrounding adapters.
- **80/80** on each of the clean-base and stacked candidate suites: 76 project tests and four focused probes. Two additional measurement tests marked ignored for normal runs were explicitly run separately. Real adapter/reqwest with cached dependencies, no full workspace or Core-dependent opaque-store suite. Original prepare/build methods also compiled into each probe binary for A/B under the same dependencies.
- **1/1** additional permanent loopback test on the combined patch over the stack (4 HTTP POSTs, 2 modes). The earlier timed retry probe exercised the real transport retry function; the permanent test intentionally uses two deterministic sends without scheduling timeouts. Both files passed rustfmt and forward/reverse checks.
- Per base, **960** combinations compare exact body bytes, headers, URL, method, stream flag, output limits (absent / 0 / 1 / 64,000 / u32::MAX), both header modes, caching, Unicode, nested tools and retry-clone shared bytes. Eight additional exact PNG comparisons per base. Matching malformed URL and header errors, missing tool, empty / 5 MiB invalid / 5 MiB + 1 oversized image failures. Existing HTTP 400/529 and context-vs-output-limit tests passed.
- Real HTTP/1.1 loopback: two deliberately timed-out attempts, then success on attempt three, both stream flags and versions. Identical target, headers, Content-Length and payload on each attempt. Synthetic data only; no provider traffic or real credentials.

## Matched stage measurements

Each process measured from a prepared synthetic canonical request through the actual reqwest builder. Linux high-water growth is the difference in VmHWM before and after this phase; PSS growth is the separate retained reading with the built request alive. Heap is peak live requested bytes above setup, **not** one of those OS counters. Results below are medians from main (10 fresh runs per side per row, half with stream, random order). Images use distinct references to the same locally generated 512 × 384 RGB PNG of 590,456 bytes; the real image encoder reads and encodes every reference.

| Input | Additional live heap, B | RSS high-water growth, KiB | PSS growth after preparation, KiB |
|---|---:|---:|---:|
| Four images merged into one user message | 9,458,666 → 7,090,861 | 6,070 → 3,846 | 3,340 → 3,340 |
| Four images, alternating user/assistant rows | 9,465,535 → 7,091,127 | 6,066 → 3,852 | 3,348 → 3,348 |
| Single image, separate turn | 2,369,245 → 2,369,190 | 1,336 → 1,334 | 840 → 840 |
| 256 text rows × 3 KiB | 1,917,287 → 764,617 | 1,048 → 1,052 | 978 → 946 |
| 1,024 text rows × 512 B | 2,414,055 → 1,325,219 | 2,040 → 2,040 | 2,036 → 2,036 |

The stacked merged-image result replicated at **6,102 → 3,940 KiB** RSS growth (six runs per side), with retained PSS still 3,340 KiB. One attachment or many short strings do not give the same OS-level gain. There is no consistent speedup: merged PNG median 4.83 → 4.63 ms on main and 5.21 → 5.40 ms stacked. The extreme 4,096 × 4 KiB text stress case showed 26.9 → 31.2 ms on main and no RSS gain; it is not a realistic context-sized workload. This is a reduction of the **temporary** peak for large multipart requests, not lower idle PSS or whole-application performance.

Local reproducer: `python3 -B run.py stack` then `python3 -B stats.py` and `python3 -B permanent.py`. The 948 fresh measurement processes (608 main + 340 stacked) span normal, stress, single-role, alternating-role and PNG controls. See `summary.json`, per-base JSON samples, `main.log`, `stack.log` `final.log` and `permanent.log`. No binaries retained. No upstream writes.
