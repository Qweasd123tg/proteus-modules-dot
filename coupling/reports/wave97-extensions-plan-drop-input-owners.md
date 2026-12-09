# Plan: release discarded raw arguments before building rows

**Status: verified at the native Extensions package boundary.** Extensions [`9b9334bd89178befdd56abb57e3757fe5f511477`](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477), audit checked against [Dot `07ae8c9194bd4d125297c24d013a6d8fb5a9c6f1`](https://github.com/Qweasd123tg/proteus-modules-dot/commit/07ae8c9194bd4d125297c24d013a6d8fb5a9c6f1). Two production lines in [`packages/plan/src/model.rs`](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/packages/plan/src/model.rs), blob `dc6acf0f68fa445a0a851a6ad5ccf1bdef9f48e6` → `2287c915021720c52e7e3b99113b8545bb76bd33`.

The compact Plan reply intentionally carries both original and effective arguments. After moving the selected arguments out of the tool object, the Plan projection no longer needs that object. Likewise, after moving its `plan` array out of the chosen argument object, it no longer needs other argument fields. Drop each discarded owner directly at that move boundary, before entering optional serialized-argument decoding and before allocating the typed row projection respectively. Both the typed-object and legacy string paths retain the existing selection and error behavior. No SDK, permissions, cache keys, request, or widget format changes; there is no new state.

**Native witness.** Same source parsed in both arms, Rust 1.95.0 direct `rustc --test -Dwarnings` linked with the real prebuilt SDK and serde_json 1.0.152 from the original lock (SHA-256 `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`). An isolated test-only allocator observed only two exact source buffers, a displaced 512 KiB original value and a 256 KiB unused field in the selected object. Stock code retained both at both observation points; the candidate released the displaced value before the decode branch and both before step projection. The fixture checks the selected Unicode steps and `План 1/2` before testing those lifetimes. It measures deallocation order on synthetic inputs, not decode speed, application RAM or FPS. The targeted regression failed only its lifetime assertion before and passed **1/1** after. The uninstrumented package passed **24/24**. The merged source with Dot #0176, #0257, #0264, and #0279 applied after the patch also passed **28/28**. Strict forward/reverse and Rustfmt clean. No installed extension process, Desktop, external endpoint, or real provider tested.

**Reproduce** from a temporary checkout at the source SHA. The companion diagnostic inserts markers into either source arm and defines the observing unit-test allocator. Its additions are test-only and are not part of the production patch. The commands use the original lock, with no unrelated packages built.

```sh
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
cargo +1.95.0 fetch --locked --target x86_64-unknown-linux-gnu
cp packages/plan/src/model.rs model-rust-before
python3 instrument.py
# A: expect the final release-order assertion only to fail.
cargo +1.95.0 test --frozen -j2 -p extension-plan --bin plan compact_plan_drops_discarded_data
cp model-rust-before packages/plan/src/model.rs
git apply --whitespace=error-all plan-release-unused-projection-source.patch
cp packages/plan/src/model.rs model-rust-after
python3 instrument.py
cargo +1.95.0 test --frozen -j2 -p extension-plan --bin plan compact_plan_drops_discarded_data
cp model-rust-after packages/plan/src/model.rs
cargo +1.95.0 test --frozen -j2 -p extension-plan --bin plan
```

Production patch SHA-256: `3f66633b22f02590d02745aa2f939ef1b5a9a3cb6bfe4b75b0c6fe74221103c6`. Diagnostic script SHA-256: `f446201c66127f0325061e02dcfaf64c4854b94e04216dfe167a0eefa149d23e`.

[Production patch](../ready/0356-extensions-plan-release-unused-projection-source.patch) · [test-only instrumentation](../diagnostics/plan-projection-drop-instrument.py).
