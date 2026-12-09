# SDK: borrow the window's visual error when drawing a panel overlay

**Status: validated at the native SDK boundary.** Extensions [`9b9334bd89178befdd56abb57e3757fe5f511477`](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477), checked against [Dot `53ba5ed0f37cebf4ac16b89c3e0a1b21ca25a319`](https://github.com/Qweasd123tg/proteus-modules-dot/commit/53ba5ed0f37cebf4ac16b89c3e0a1b21ca25a319). Only [`sdk/src/host.rs`](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/sdk/src/host.rs), source blob `75f46a6466c9b8a179906367f18bf8c5a720739f` → `718d04868ce7d81d4301ee17d3ca19fa4c259cef`.

After a non-badge surface renders, the host overlays its window's visual-preference failure if one is present. The overlay routine took a mutable receiver although it only reads shared state and sends a frame. Make its receiver read-only, so the caller can borrow the error directly from its window instead of cloning it before building the overlay. The error box, retry control, previous surface, window identity and dispatch order are untouched. This is not the separate badge error tail (#0361); neither badge handling nor any settings write path changes.

**Native A/B:** exact SDK source, Rust 1.95.0 direct `rustc --test -Dwarnings`, original locked dependencies (lock SHA-256 `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`). One synthetic 262,139-byte error yielded **3 → 2** allocations of that exact length inside the unit-test render path (temporary clone removed; display string and captured JSON remain). The fixture verified error text, retry action, previous panel root and no error in the neighboring same-session window before asserting the allocation count. A failed only the final allocation assertion; B passed **1/1**. Captured two frame JSON lines were byte-identical (SHA-256 `1f6d2c4b6ad3d9a5c39c4b6b83fb78f4e3d6b195876031de6356e1e63742bdec`). Uninstrumented SDK **103/103**; separately stacked Dot #0361 with the candidate **103/103**. Strict forward/reverse and Rustfmt pass. This is a synthetic allocation witness, not a Desktop process/graphics, wall-clock or PSS measurement.

**Reproduce:** temporary checkout at the source SHA, original lock. The diagnostic installs a fixture-only allocator and must not be integrated with product code.

```sh
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
cargo +1.95.0 fetch --locked --target x86_64-unknown-linux-gnu
git apply --whitespace=error-all sdk-panel-borrow-visual-error-probe.patch
# A: expect only the final allocation-count assertion to fail.
PROTEUS_FIXTURE_EMIT_FRAMES=1 cargo +1.95.0 test --frozen -j2 -p proteus-extension --lib panel_overlay_reads -- --nocapture
git apply --whitespace=error-all sdk-panel-borrow-visual-error.patch
PROTEUS_FIXTURE_EMIT_FRAMES=1 cargo +1.95.0 test --frozen -j2 -p proteus-extension --lib panel_overlay_reads -- --nocapture
git apply -R --whitespace=error-all sdk-panel-borrow-visual-error-probe.patch
cargo +1.95.0 test --frozen -j2 -p proteus-extension --lib
```

Production patch SHA-256 `af740b0bdfb5e1f4582c431525e5795dbe1596f171c6957688da3a699f41c678`; fixture patch SHA-256 `c1b17e36512c0236335b7eee4a52453bc9f40374c4534ff2171c0be9a2e3546b`.

[Production patch](../ready/0372-extensions-panel-borrow-visual-error.patch) · [test-only diagnostic](../diagnostics/extensions-panel-borrow-visual-error-probe.patch).
