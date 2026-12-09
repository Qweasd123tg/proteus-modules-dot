# Usage: fold each cached request snapshot once

**Status: verified at the native Extensions package boundary.** [Extensions main `9b9334bd89178befdd56abb57e3757fe5f511477`](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477), audit checked against [Dot `d4f219f80a925c53f14881107ba6f57dc426eb19`](https://github.com/Qweasd123tg/proteus-modules-dot/commit/d4f219f80a925c53f14881107ba6f57dc426eb19). Only production file [`packages/usage/src/main.rs`](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/packages/usage/src/main.rs): blob `423e4ee25c719cce1efbb84def244c71044b1ace` → `3bdb29824602b02491260e7b061a6afe05754d81`.

The SDK’s Analytics already shares a fresh decoded `Arc<Value>` between redraws, but Usage rewalked every row of that same reply. The one-slot view cache stores only typed numeric totals, plus a weak identity for the immutable reply. It does not hold a strong reference to the log; TTL, session/query selection, invalidation and encoded-byte budget still belong to Analytics. A different reply, even from the same session, cannot match that weak identity. Releasing the final report view clears both caches. On a miss, or when switching between two different cached replies, the summary still folds the incoming rows; no benefit is claimed there.

**Native A/B.** Rust 1.95.0, `rustc --test -Dwarnings` with the real SDK prebuilt from this exact source and unchanged Extensions lock (SHA-256 `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`, serde_json 1.0.152, ureq 3.4.2). The test compiled exact Usage sources. It drove the real Usage popup and non-networked production SDK behavior apart from three inert localhost GETs. For deterministic redraws it uses the SDK cache with TTL disabled; `run_settled` and final close/reopen exercise real invalidation paths. On 12 renders of the 5,000-row cached report: **60,000 → 5,000 request rows folded**. Including an event refresh (3 rows, twice rendered) and a reopen (2 rows): **60,008 → 5,005**. A fails only on the operation-count assertion; B passes. All **15 view JSON frames** match byte-for-byte, concatenated SHA-256 `5a618a638c70413f2702de102eb35f483c195c46105f139f03cd9cf8e1771810`. Without the fixture, B stock **8/8**. Rustfmt, strict forward and reverse application, and exact source byte comparison passed. Counts are not frame time, whole-app memory, or measured wall-clock speed. Installed extension process/GUI not run.

**Integration:** The old Dot #0019 token reporting behavior is already present in upstream. Dot #0132 (session-scope wording) overlaps extracted rendering code and must be carried into `render_summary` if integrating both; don't discard its labels or request-detail field. Manual combination preserving #0132's three display edits, its badge wording, its regression and #0252's report tests compiled and passed **10/10** by the same direct native route. The supplied production patch is nevertheless pinned to the tracked upstream; no duplicate bridge patch.

**Reproduce:** In a clean temporary checkout at the source SHA, the diagnostic patch adds only a test and a test-only counter in `summarize`; do not integrate it.

```sh
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
cargo +1.95.0 fetch --locked --target x86_64-unknown-linux-gnu
git apply --whitespace=error-all usage-summary-probe.patch
# A: expect the single "each usage snapshot ... folded only once" assertion.
cargo +1.95.0 test --frozen -j2 -p extension-usage --bin usage repeated_usage_view -- --nocapture
git apply --whitespace=error-all usage-summary-by-snapshot.patch
cargo +1.95.0 test --frozen -j2 -p extension-usage --bin usage repeated_usage_view -- --nocapture
git apply -R --whitespace=error-all usage-summary-probe.patch
cargo +1.95.0 test --frozen -j2 -p extension-usage --bin usage
```

Production patch SHA-256: `6c23d7f269e8ca5ebacdc2c101e081d12f25974f321aca3b6c00c9f5cf4063fb`. Diagnostic SHA-256: `cc6c83bb127857bf6e6568acdd730df42d8fad5161bd4fdc7c96b335dbf581ce`.

[Production patch](../ready/0354-extensions-usage-summary-by-snapshot.patch) · [test-only diagnostic](../diagnostics/extensions-usage-summary-probe.patch).
