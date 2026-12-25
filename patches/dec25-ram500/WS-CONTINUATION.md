# Modules: eliminate the cloned Codex continuation payload

**Draft, not a whole-product acceptance.** Large memory saving only while the native Responses WebSocket worker is sending a substantial continuation. Does not reduce idle memory or shrink the wire. Does not modify dependencies, prefix identity proof, retry authority, TLS, credentials, protocol, or pool lifetime.

The adapter retains the original request until it knows the server recognizes a continuation. Previously it additionally cloned all new input rows and option values before creating the outgoing JSON frame. The draft serializes a borrowed view of those rows/fields. It preserves the old top-level JSON member order with either serde_json map backend. For a full send with no reference, discard the source before passing the serialized string to the socket. Only a qualifying first-frame missing-reference error can trigger the existing retry with the complete original.

**Base and scope.** Built the unmodified and candidate native release model workers from Modules `2d8220093ce7c48328e663cfd858d8e7a21ae3dc`, Rust 1.100.1 and locked dependency tree, without editing tungstenite. Checked the new main `80c28021c20d98003f0f9d6a1586fe677546b7a2`: its only five changed files are documentation, the context-preparation hook and coding-workflow. Neither module is in the worker’s dependency graph. Restored all five pinned Git blobs into an exact parent snapshot, verified their Git IDs, and passed apply on that tree, reverse-check on the candidate and locked fresh-source release build. The newly built candidate binary is byte-identical to the measured one. Source preimage Git blobs: `websocket.rs` 3823f9b2, `websocket/prefix.rs` ab0e40c4; Cargo.lock efb1ce88.

**Evidence (real workers; local synthetic service, not Core/GUI):** on each independent worker, a warm turn, two consecutive separate turns with a valid 4.69 MiB image, then a short follow-up over the same socket. Three interleaved A/B/BA pairs per case. Medians of sampled peak **anonymous PSS**, MiB:

| Workers | First image before / after | Second image before / after |
|---:|---:|---:|
| 1 | 26.9 / 20.7 | 39.5 / 33.2 |
| 2 | 53.8 / 41.3 | 78.9 / 66.4 |
| 4 | 107.7 / 82.6 | 157.8 / 132.8 |

24 native memory case runs including the all-small four-worker control; 13,531 group samples, all zero swap. After the small follow-up the four large workers settled at 31.4 / 31.4 MiB anonymous: the cut is transient. Baseline and candidate emitted identical provider frames in the native fixture, including cancellation/reconnect. A first-frame missing-reference reply to the second 6,556,531-byte image delta triggered exactly one identical 13,112,911-byte complete fallback on both; the next turn was a 565-byte continuation on the same socket.

Separate randomized local timings: 48 A/A and 48 A/B pairs (192 fresh single-worker cases), identical wire digests. The first text medians on images 1 and 2 were 58.13 → 55.98 ms and 56.25 → 57.57 ms. Adjusted paired differences −3.12 ms (95% bootstrap interval −7.40..+1.62) and +0.40 ms (−4.77..+5.35); p95 noisy. No global speed or zero-regression claim. The full workspace test run could not resolve the uncached dev-only `agent-client-protocol 2.1.0` offline. Product gate: application-wide Pss_Anon/total PSS and first text/tail under identical realistic workloads; do not add these numbers to the alternative tungstenite lab draft.
