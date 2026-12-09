# Files: release the previous panel input when a view changes surface

**Status: validated for the native Files extension.** Extensions [`9b9334bd89178befdd56abb57e3757fe5f511477`](https://github.com/Proteus-harness/Proteus-desktop-extensions/commit/9b9334bd89178befdd56abb57e3757fe5f511477), checked against Dot [`0eb2408b2ad386f41f77517ea95e1b1b25b11bc2`](https://github.com/Qweasd123tg/proteus-modules-dot/commit/0eb2408b2ad386f41f77517ea95e1b1b25b11bc2). One production file, [`packages/files/src/main.rs`](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/packages/files/src/main.rs), blob `cd99e7618bb7474c3699c34aa599e8dee0317669` → `04818e47a97eabb9fd5dc9f53977a2f94649cc03`. No production SDK changes.

The Files panel keeps each view's compact row/status snapshot so polling can avoid re-encoding an unchanged tree. A [new surface on an existing view ID](https://github.com/Proteus-harness/Proteus-desktop-extensions/blob/9b9334bd89178befdd56abb57e3757fe5f511477/sdk/src/host.rs#L819-L865) updates the SDK route without a close event. Previously its old snapshot could survive even when the Files panel was gone. Remove only that view's snapshot before a non-panel render, including Preview's early return. Remaining panels continue to share the snapshot. Nothing changes in the file listings, document cache, output widget schema, or ordinary panel update path. This fixes input snapshot ownership, not cache policy for file bodies.

**Checks:** Rust 1.95.0 and the exact original Extensions lock (SHA-256 `321ab2dd5866021789c9d825e1e637ef98ad192e7212ddadf01747a22bd234e6`). Exact Files and SDK production files in an isolated checkout; exact workspace manifests and placeholder targets for unbuilt sibling packages. `cargo test --frozen -j2 -p extension-files --bin files` after removal of test instrumentation: **56/56**. Strict apply and reverse, exact byte comparison, Rustfmt clean, and previously published Files highlight patch #0165 still applies after this patch.

The separate diagnostic drives the real SDK render/close handler with an inert in-memory listing and two panel views. Rebinding one ID to Preview is not accompanied by a close. Baseline fails only at the rebound view's retained ownership assertion; candidate passes, showing the remaining view still owns the snapshot, the sibling close releases it, and the first ID can reopen a panel. All three overlapping view frames are byte-identical (combined SHA-256 `0290565728bfcec525815e8d9a0a29c4da94a68997d7be3d9984bf990252bd01`); the patched sequence reaches a fourth frame on reopen. No separate installed process, graphical Desktop, RSS/PSS, or timing measurement.

**Reproduce** from a temporary clean checkout of that SHA using the original lock. The diagnostic patch exposes a test-only wrapper around the SDK's normal handler; do not integrate it into production.

```sh
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0
cargo +1.95.0 fetch --locked --target x86_64-unknown-linux-gnu
git apply --whitespace=error-all files-panel-rebind-probe.patch
# A: expect only the targeted "rebound view still owns" assertion to fail.
cargo +1.95.0 test --frozen -j2 -p extension-files --bin files rebinding_one_files_panel
git apply --whitespace=error-all files-panel-inputs-rebind.patch
# B: the same diagnostic is expected to pass.
cargo +1.95.0 test --frozen -j2 -p extension-files --bin files rebinding_one_files_panel
git apply -R --whitespace=error-all files-panel-rebind-probe.patch
cargo +1.95.0 test --frozen -j2 -p extension-files --bin files
```

Production patch SHA-256: `3a97b7801de991fb73620630d845094c2cf6440850c4ed0df05b5b1c97a65d1f`. Test-only patch SHA-256: `2f6eb03df3dafa46dd90b8612be9e6b6b453400c632282f02fa13eb62cfb3aca`.

[Production patch](../ready/0349-extensions-files-forget-panel-on-view-rebind.patch) · [diagnostic](../diagnostics/extensions-files-panel-rebind-probe.patch).
