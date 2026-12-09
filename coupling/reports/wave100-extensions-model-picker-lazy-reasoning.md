# Model popup: project reasoning only on the page that draws it

**Status: validated at the native Model extension boundary.** Extensions [`9b9334bd89178befdd56abb57e3757fe5f511477`](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477), audit checked against [Dot `552e423ef380bc7bbfc678e568fdbcf423ac5c24`](https://github.com/Qweasd123tg/proteus-modules-dot/commit/552e423ef380bc7bbfc678e568fdbcf423ac5c24). Only [`packages/model/src/popup.rs`](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/packages/model/src/popup.rs), Git blob `9d02b3be625072805d06caed242b9bda5e9e8ee9` → `ce6c3b5b3ff18c14ac05e4d28dca07b35f803253`.

The model list only needs to know whether two distinct explicit reasoning options exist, to decide whether it has a summary page to go back to. Resume the same iterator only if rendering the actual reasoning stepper; preserve input order, duplicates filtering, selected index and action semantics. In the pending-model summary, a host without the stepper capability does not need the provider catalog options, so check its feature before looking them up. No new state, schema or provider call. The supported summary still reads every option it will display. The model-list win is bounded by the length of the unused option tail, and normal profiles may expose few options.

**Native A/B.** Rust 1.95.0 direct `rustc --test -Dwarnings` with exact package source and the real prebuilt SDK and serde_json from the original Extensions lock (SHA-256 `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`). Two inert instrumented Model tests: a synthetic 512-option list examines **512 → 2** rows (summary still reads all 512 and picks index 42); unsupported host examines pending catalog options **one time → zero** while the supported host still displays the same disabled stepper and selected default. A fails only the two intended work-count assertions; B passes them. **8,192** combinations across four capabilities, model choices, catalog errors/hidden routes, efforts and extra settings, pending state, and both popup routes yielded exactly the same serialized widget JSON including key order. B uninstrumented stock **26/26**. Dot #0039 and #0094 are already present on the exact baseline; #0171 applies after this patch and combined native stock is **27/27**. Strict apply/reverse and Rustfmt clean. No installed Desktop or measured FPS/latency/RAM.

**Reproduce:** use a temporary checkout of the source SHA with the original lock. The diagnostic script only adds counters and tests; restore the target files before applying the production patch and after the test.

```sh
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
cargo +1.95.0 fetch --locked --target x86_64-unknown-linux-gnu
cp packages/model/src/popup.rs popup-before
cp packages/model/src/settings.rs settings-before
python3 instrument.py
# A: two count assertions should fail; other filtered tests still pass.
cargo +1.95.0 test --frozen -j2 -p extension-model --bin model model_
cp popup-before packages/model/src/popup.rs
cp settings-before packages/model/src/settings.rs
git apply --whitespace=error-all model-project-reasoning-only-in-summary.patch
cp packages/model/src/popup.rs popup-after
python3 instrument.py
cargo +1.95.0 test --frozen -j2 -p extension-model --bin model model_
cp popup-after packages/model/src/popup.rs
cp settings-before packages/model/src/settings.rs
cargo +1.95.0 test --frozen -j2 -p extension-model --bin model
```

Production patch SHA-256 `8f145774eb220ef61b8aa271422abef7a2a85245db84deea72eb7b33caadd6f8`; diagnostic SHA-256 `bb5875b4fd94230e3793de7602f91e3b1c2632aada242588d3f324b1cd7d8369`. Differential harness `compare.rs` SHA-256 `aa713679ec11102c5abcd72772dec82c131005dda443cd94129b8e3d51032975`; place clean original and candidate popup source at `originals/before.rs` and `originals/after.rs` and link the same original-lock SDK.

[Test-only instrumentation](../diagnostics/model-picker-lazy-reasoning-instrument.py) · [differential witness](../diagnostics/model-picker-lazy-reasoning-compare.rs).
