# ARCH190 Build — one owner for prepared TUI workspace (#0927)

**READY for the exact source series and scoped tests only.** The terminal producer now returns the working directory it used to prepare OpenTUI alongside the prepared environment. Both `portable.install_tui` and `release.tui_gate` use that value for Cargo instead of reconstructing `source / "packages/cli-rs"`. This eliminates two competing derivations in source (three sites become one; each route computes it once rather than twice). The existing pin manifest deliberately retains its source marker, and component licenses still come from the explicit source root. There is no new public API, new dependency, alternate source selection or change to the accepted toolchain.

* Build script lines: **+5/−6 (−1)**; build bytes **−28**. Existing fixture adaptations: **+7/−7**, +105 bytes. App/runtime source untouched. No speed or RAM inference.
* Preserve the same Linux/native-host guard, browser-independent local bootstrap, offline flag, native artifact and all 16 notice checks, Cargo's exact manifest/artifact selection, package file modes, stage-local writes, stage read/receipt checks and release pin/provenance. The standard "wrong pinned TUI revision refuses publication" regression ran on both sides.
* Candidate carries forward the same lexical Path. The installation helper resolves its Cargo cwd exactly as before; the release gate keeps the same caller-supplied lexical cwd before subprocess dispatch. Symlink alias behavior is covered without changing symlink policy.

## Exact patches

Desktop latest is `60b0612f74337388fe4d42dd172a5083cd7d6db6`. Historical unmodified Desktop is `8814d334d39484e34da734d324d1e34ff415cc53`. Core `438d692256c7ba7816752ce707d71127a6ceed73` is unaffected (no Core build). Dot anchor `0125b83fbd60c4d2c596d616cecbf3ccc89584c7`; history includes all 111 Desktop predecessors through #0921 as recorded in `full-stack.tsv`.

| Input | Exact patch (SHA‑256) | Before tree | After tree |
| --- | --- | --- | --- |
| Latest | `build-one-prepared-tui-workspace.patch` — `2f4adb387c671557a941d5de39a29dfe0f0a62da1ad16f0321fbd0c0dab66743` | `533ca65d278b52f9e08f4aeec408af3a7e9cf884` | `18d870f66250fe7b62fd4b262075d9b0952c3f63` |
| Pristine | `build-one-prepared-tui-workspace-old-stock.patch` — `46a5f1d2cd11cf71491482e8560465fe4f3a6b2108a37537e4906f4d3d3bf3b6` | `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64` | `5482dcab39892fd581a0e936b198980e604b95f3` |
| Canonical archive after #0921 | `build-one-prepared-tui-workspace-after-0921.patch` — `5d13edd0bc147c085386e9991812efc576cbe543875747150252a3554d54bd7f` | `4e01fc6dbb4663c1c392244a946f5d44afe888aa` | `7ae09939580fbc50d676caf846cbd77e1d9d3bdd` |

Apply only **one** variant, matched to the target input lineage; do not stack variants. The main hunks also apply to pristine, but the pristine artifact provides exact blob headers. The historical context follows #0867's existing Cargo helper rather than reintroducing old inline staging. Strict checked forward and reverse (no 3-way, whitespace errors refused), double application rejected, each predecessor verified at its known result tree; strict reverse of all 111 restored pristine.

## Evidence

See `verification.log`, `controls.log` and `attestation.json`. Tests use the production Python entry points and real filesystem/subprocess dispatch. A/B employs a local inert Python OpenTUI helper, inert `rustc`, and an inert Cargo CLI emitting compiler-shaped NDJSON. The installed bytes are a test artifact, not a real built terminal. Across 15 paired environment/failure profiles and both routes, 30 observations per A/B include argv and cwd before spawn, actual child cwd/settings, stage file digests and modes, unchanged errors, parent output and child stderr. Per variant there are 12 successes, 18 expected failures, and 68 genuine fixture subprocesses. Temperature or speed is not measured. Case coverage includes Forge and explicit/relative paths, symlink alias, offline archive/cache flags, non-Linux, cross-target, bootstrap exit, missing notices, Cargo exit, wrong Cargo manifest and duplicated artifact emissions, absent Cargo binary, and failed source-notice copy. Scope is both argument handoffs and terminal component staging, not publication of a full distribution.

A separate handoff test selects a distinct fixture workspace in preparer while callers receive the original pinned-source argument (the explicit license source remains original), then asserts both Cargo invocations honor the returned location. Reintroducing either independent derivation, dropping the OpenTUI notice check, or eliding `--offline` all fail the witness on both Pythons. This seam test does not allow production callers to substitute upstream sources.

No actual Cargo/Rust compilation, OpenTUI fetch or unpack, complete Portable, GUI, real provider, release publication or remote write. Existing provenance/receipt guards were kept, not certified against freshly built production assets by this fixture: a future acceptance run needs explicit clean patched inputs and verification of both staged records and running binary provenance, not only `--pinned` or a successful `--plan`.

Verification completed on CPython 3.12.16 and 3.13.5: **150/150 existing tests** on every pristine/latest/archive side, in AB and BA order. The test IDs, all 30 normalized observations and child's stderr matched across **all 24 runs**. One exact reference is retained in `witness.jsonl`; it contains only synthetic data. Four mutations were detected on each Python, and the independently redirected workspace was accepted by both unmodified candidate entry points.
