# Core: rank workspace paths without a second owned inventory

Base: `Proteus-harness/Proteus-core@550603155239238fdf73777d53d77f327d1e7a71`.

**Remove:** workspace search previously expanded file paths into a full owned candidate table, including copied directory prefixes, then built a second table for scores. It now borrows the original paths and parent prefixes directly into the rank buffer, and copies only response paths.

**Keep:** Git remains the owner of the tracked/unignored file inventory, the bounded walker remains the fallback, and the same scorer and filesystem probe decide the response. The sort still uses descending score, shorter path, then lexical path. Directory-first on an exact path tie is now explicit; identical file records are indistinguishable. Existing 200-result and truncation behavior, deleted-index handling, authentication and workspace boundaries are unchanged.

**Verification:** native locked offline Core tests, including the existing Git-ignore/cwd and HTTP routing cases. New real local Git fixtures check a tracked file replaced by a directory at the same path and deleted entries on both sides of the 200-result cap. The same fixtures also run against the stock implementation.

## Isolated allocation probe

`allocation-probe.rs` uses the exact before/after search bodies, with only their module doc-comment markers removed for `include!`. It substitutes a Git-inventory response of `None`, so this comparison exercises the same real bounded filesystem walker in both copies, not the Git subprocess path. The optional instrumentation counts allocator calls and peak simultaneously live Rust requested bytes, not process RSS, runtime or time to first paint.

For reproduction, use a Cargo 2024 scratch project with `anyhow = "1"`, `serde = { version = "1", features = ["derive"] }` and `serde_json = "1"`. Put the probe at `src/main.rs`; place stock/patched `search.rs`, replacing leading `//!` with `//`, at `src/old.inc` and `src/new.inc` respectively. The fixture has `src/module-000/nested/widget-000.rs` through module 119 / widget 059 and one `src/Ωmega.rs`, all empty. Run `cargo run --offline -- /path/to/fixture`. The probe asserts exact serialized results for every query.

Probe result (Rust 1.100.1, 7,201 files, 241 derived parent prefixes; four exact response comparisons):

```text
src: allocation_calls 39183 -> 38939; peak_live_requested_bytes 1318714 -> 1318714
widget 019: allocation_calls 39180 -> 38936; peak_live_requested_bytes 1318727 -> 1318727
Ω: allocation_calls 38369 -> 38126; peak_live_requested_bytes 1318712 -> 1318712
missing-this-pattern: allocation_calls 38363 -> 38120; peak_live_requested_bytes 1318748 -> 1318748
```

Peak requested bytes did not move in these runs.
