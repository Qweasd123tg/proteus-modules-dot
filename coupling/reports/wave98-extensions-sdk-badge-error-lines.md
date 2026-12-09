# SDK badge: borrow retained errors when writing the display frame

**Status: validated at the native SDK boundary.** Extensions [`9b9334bd89178befdd56abb57e3757fe5f511477`](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477), audit checked against [Dot `a19b8f15e80a63fc3c2c07b1b12c730981ff8b4f`](https://github.com/Qweasd123tg/proteus-modules-dot/commit/a19b8f15e80a63fc3c2c07b1b12c730981ff8b4f). One production file, [`sdk/src/host.rs`](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/sdk/src/host.rs), blob `75f46a6466c9b8a179906367f18bf8c5a720739f` → `833668a00065b95d1412e88d05e9191852eb3cf3`.

The SDK appended copies of the persistent command and visual-preference errors to each transient badge lines vector before serialization. Serialize a borrowed sequence instead: existing supplied lines, command error if present, contextual visual error if present. No change to the public signature, state selection or panel failure paths. Existing hidden/default-face behavior and explicit null remain distinct. This removes work only where at least one borrowed error would otherwise be appended. No benefit is claimed for error-free redraws.

**Native A/B.** Rust 1.95.0 direct `rustc --test -Dwarnings` with exact SDK source and the original locked dependencies (lock SHA-256 `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`; serde_json 1.0.152). In the stock test capture path, two distinct synthetic command and visual strings (262,151 and 131,083 bytes) caused **two allocations of each size before, one each after**; the remaining allocation is the stored test JSON. The targeted witness confirms contents before testing allocation counts. B passed the witness **1/1** and all **103/103** stock SDK tests without diagnostics, including the exact wire/ordering and context-scoped error tests. Standalone non-test emitter linked both production SDK arms and printed three badge frames: hidden/default, escaped Unicode command error with a nested custom face, and explicit null. Raw stdout matched byte-for-byte (SHA-256 `1612c46fcf59e84ee1e874cb62a3672ced7d111e671d1e83c0ac1190e7537274`). Strict forward/reverse and Rustfmt clean. Those allocation counts are a synthetic witness, not app latency, RSS/PSS or FPS; no installed Desktop graphics or real model/provider used.

**Reproduce:** in a temporary checkout at the source SHA, keep the original lock. The companion diagnostic adds one SDK unit test with an observing allocator; it is not a production dependency.

```sh
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
cargo +1.95.0 fetch --locked --target x86_64-unknown-linux-gnu
git apply --whitespace=error-all sdk-badge-borrow-error-lines-probe.patch
# A: expect only the final "both tails should allocate only" assertion to fail.
cargo +1.95.0 test --frozen -j2 -p proteus-extension --lib badge_envelope_borrows_errors
git apply --whitespace=error-all sdk-badge-borrow-error-lines.patch
cargo +1.95.0 test --frozen -j2 -p proteus-extension --lib badge_envelope_borrows_errors
git apply -R --whitespace=error-all sdk-badge-borrow-error-lines-probe.patch
cargo +1.95.0 test --frozen -j2 -p proteus-extension --lib
```

Production patch SHA-256: `fafa191a069f3dd4313fed0e410315bdd41f51575756ebb7c79e525390c3b1ba`. Diagnostic SHA-256: `fbbd57ec388f6603befb2216869eaa5cdb42228369adf59c436d282560189bc1`.
