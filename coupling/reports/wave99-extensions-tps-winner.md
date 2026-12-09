# TPS: do not read a model identity for older requests that cannot win

**Status: validated at the native TPS extension boundary.** Extensions [`9b9334bd89178befdd56abb57e3757fe5f511477`](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477), audit checked against [Dot `d4e59abf122dd3af7fcd9d144b895b666a1da7aa`](https://github.com/Qweasd123tg/proteus-modules-dot/commit/d4e59abf122dd3af7fcd9d144b895b666a1da7aa). Only [`packages/tps/src/sample.rs`](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/packages/tps/src/sample.rs), source blob `bd2f6a8a118e97751b63426672a421d8a08811e0` → `c8d959612ab8f98806819ba655a82ad38e18dfe1`.

The older full `/usage` endpoint can return many already completed requests. The TPS projection used to inspect the selected provider/model on every finished ordinary row. Scan by reverse array position, and skip the model lookup when this row's finish time is no greater than the best *eligible* finish already seen. The previous maximum chose the last array row on a time tie; reverse order preserves that, even when entries are not time-ordered. Only the chosen row supplies start time, duration and output token metadata. Malformed latest metadata still reports an error rather than silently borrowing a previous measurement. No change in API, model matching rules, rendering or transport; this still visits every row. The normal `/usage/latest` one-row response benefits little or not at all; the saved work is in the legacy fallback with a selected model.

**Native A/B**: Rust 1.95.0 direct `rustc --test -Dwarnings`, exact TPS sources and prebuilt SDK/serde_json from the original lock (SHA-256 `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`). A synthetic legacy snapshot of 50,000 time-ordered requests had **50,000 → 1** model metadata lookups, with the same chosen 49,999 output tokens and 1,000 ms. A failed only its model-read count assertion and B passed **1/1**. **12,288 differential comparisons** on deterministic unsorted, tied, partial and malformed request arrays (unfiltered and two model filters) matched exact selected data or error. B stock unit tests **10/10**; stock separate TPS process checks **2/2** using only local inert HTTP fixtures; those stock process checks cover the current endpoint, not a live legacy server. Strict apply/reverse and Rustfmt clean; Dot #0077 wording change is already present and unaffected. No model endpoint/network service or Desktop used. Counts are not an app timing or memory measurement.

**Reproduce the count witness** from the indicated checkout. The companion diagnostic script adds one test and a test-only attribute-read counter, not part of the production patch.

```sh
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
cargo +1.95.0 fetch --locked --target x86_64-unknown-linux-gnu
cp packages/tps/src/sample.rs sample-before
python3 instrument.py
# A: expect only "older requests should not read model metadata" to fail.
cargo +1.95.0 test --frozen -j2 -p extension-tps --bin tps legacy_summary_ignores_model_metadata
cp sample-before packages/tps/src/sample.rs
git apply --whitespace=error-all tps-compare-finish-before-model.patch
cp packages/tps/src/sample.rs sample-after
python3 instrument.py
cargo +1.95.0 test --frozen -j2 -p extension-tps --bin tps legacy_summary_ignores_model_metadata
cp sample-after packages/tps/src/sample.rs
cargo +1.95.0 test --frozen -j2 -p extension-tps
```

Production patch SHA-256 `d2aaa4026e05e3e5bdb4480a40633b2a1a53487762dcb2fc9bc5898321c68fc3`; diagnostic SHA-256 `8bbca8ca6624edddf2b7d50051f8bcf38f99d353f774e44de9b7fc3c1599b183`. Standalone differential harness SHA-256 `34c9d8f2013814316c20046b52e99ff223f1bfa62d5beeb9397a26a0dd233b70`; link with the same prebuilt SDK, and place the two exact sample sources at `originals/before.rs` and `originals/after.rs`.

[Test-only instrumentation](../diagnostics/tps-winner-instrument.py) · [differential witness](../diagnostics/tps-winner-compare.rs).
