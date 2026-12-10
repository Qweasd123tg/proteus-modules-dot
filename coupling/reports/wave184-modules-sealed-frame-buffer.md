# W184 · Size the sealed JSONL reader to the observed frame extent

Base: Proteus-modules `88752e1cf65040e5c4753a39fc2e8d2ee151ebba`; Core dependency in its Cargo.lock: `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Checked against Dot `f053637611e764778f1777ec7e46f1fae5636214`. On this source, #0526 changes repeated seal comparison; #0533 changes individual frame-prefix encoding. Both were applied in that order in the stacked runs. #0622 sizes a different reader for the session display stage, not this private RecordStore.

The aggregate JSONL adapter reopens checked logs; the execution-log adapter also revisits the complete prefix to fold its one admitted row or its two completed rows (each at most 1,280 bytes). Previously each operation requested the default 8 KiB Rust read buffer. Bound read-ahead by the **frame byte extent**, excluding the seal, with a floor of one byte and a ceiling of 8 KiB. This is not a new record-size limit. The floor keeps a real EOF read for an empty verified snapshot. Reopen still verifies the seal and its claimed extent against the file stamp before using it. Digests, visitor validation, lease/stamp checks, syncs, final EOF probe and encoding are unchanged.

**Native adapter result (requested allocation bytes per call; synthetic, one real private slot on Linux):**

| JSONL execution-log read | Upstream → patched | With #0526+#0533 → same stack + patch |
|---|---:|---:|
| Admission only, live writer | 12,599 → 5,034 | 11,687 → 4,122 |
| Verified completion, live writer | 15,513 → 8,590 | 14,451 → 7,528 |
| Verified completion, reopened reader | 28,707 → 21,784 | 28,026 → 21,103 |

This includes the adapter's normal fold and metadata checks. The probe calls the actual `JsonlRecordStore` in the Modules tree, with exact Core record-store and execution-log contracts, kernel IDs and composition/authority types. It creates a private temp root, persists admission and completion, retries completion and verifies the same receipt, reopens through the read binding, checks the result and pages both rows. All four builds produced the same serialized receipt. No fake filesystem or lock implementation.

**Bounds and checks:** Rust 1.95.0, direct native compile of the exact `record-store` library with its sealed-jsonl feature; direct dependency versions checked against Cargo.lock. Two native filesystem fixture tests plus one real adapter lifecycle test passed on each of upstream, patched, stacked upstream, stacked patched. Two additional tests of the candidate reader checked the actual file read at nominal zero extent and the cap at `u64::MAX`. The library's own test target with only that feature contains zero built-in tests; these results are the external fixtures, not a full workspace test.

- Eleven physical layouts per build: empty, short, multi-row, 8,191 / 8,192 / 8,193 bytes as one or multiple frames, and larger split frames. Lookup, ordered scan, repeated scan, reopening writable and appending all succeeded; exact file SHA matched across the four builds in every case. Visitor/validator errors still propagate; a failed visit leaves the handle unusable.
- Empty stand-alone reopen requested 10,812 → 2,621 bytes; visit 8,932 → 741. One 128-byte frame saved 8,064 bytes per operation; two frames totalling 2,024 bytes saved 6,168. At 8,192 bytes and above tested allocation totals were unchanged. Numbers are aggregate allocation requests, **not** sustained memory, peak RSS, throughput, or latency.
- Patch forward/reverse application checks passed independently and after #0526+#0533; rustfmt check passed. No process, HTTP, GUI or portable build was run; unrelated storage formats were not changed.
