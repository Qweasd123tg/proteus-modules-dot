# W138 Modules: project streamed fallback rows directly into terminal output

Base Modules `da2899f32b4f15811c509d261d78d6f4717ea643`, Core lock `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; compared with Dot `df7b31fe130aff5a4f48c62901f3c9872132b316`. #0339 (text position) is present in the source; no additional ready patch for this seam was found. No wire or public API changes.

The normal Responses adapter reconstructs saved text/refusal deltas when the terminal output and completed items have no visible content/tool calls. Previously it materialized a separate vector of *all* reconstructed JSON items before the first replacement/append. The private finalizer now accepts a deferred iterable, and the real producer supplies its ordered iterator directly. Only the current replacement has to coexist with the previous rows prior to insertion. Existing first-same-ID replacement, stable append order, error precedence, and the authoritative fast path stay unchanged. The saved deltas are borrowed, **not drained**: reconstructing a second terminal result on the same translator is a deliberately tested behavior. Three negative-test closures gain return annotations to keep their panics as never-called sentinels.

**Verification.** Rust 1.95.0; independent direct compilations of original/modified adapter sources. 19/19 before and after (17 existing offline tests, two new diagnostic tests). 288 traces, each including two consecutive terminals. Ordered emitted events, messages and refusal metadata, ID equality and complete provider metadata matched byte for byte after replacing independently generated UUIDs with first-occurrence ordinals in each trace. Same SHA-256 of the serialized normalized traces: `7680b34603814cd6a520dcf3ead5ba77c48694a7a697f41d54100950add67b6b`. Also verified forward/reverse clean application and rustfmt.

**Synthetic additional process-heap peak above entry to terminal translation** (not RSS or whole-app memory), 64 output indices, 64 KiB of source text per index:

| Final response shape | Before, bytes | After, bytes |
|---|---:|---:|
| Empty terminal output, distinct IDs | 8,501,864 | 8,501,864 |
| Same IDs as 64 nonemittable whitespace placeholder rows | 8,579,749 | 8,501,864 |
| All 64 indices reuse one ID (synthetic replacement stress) | 4,283,538 | 134,361 |
| Terminal supplies one complete authoritative message | 3,232 | 3,232 |

In each reconstructed case one temporary allocation of 4,608 bytes was eliminated; authoritative case unchanged. The large decrease is **only** for the deliberate duplicate-ID replacement stress. For distinct IDs the output and owned canonical messages dominate the peak, which did not move. No claim of proportional product memory or speed improvement. Tests of exact projection sources use the pinned Core stream/message/failure/request/response definitions; ancillary domain/dependency rlibs are from the earlier local target. No full Cargo, Core integration/HTTP, actual provider, model, tool, GUI or network was run.

Reproducer: place `run.sh`, `probe.rs`, `cases.rs`, `types.rs` and `source.patch` together. With the specified Rust compiler on PATH, run `bash run.sh <Modules git checkout> <modules-target/debug/deps> <Core git checkout>`.
