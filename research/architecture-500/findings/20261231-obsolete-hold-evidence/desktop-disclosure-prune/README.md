# Desktop disclosure prune — V1 and V2 (HOLD)

Documentary evidence only. Neither candidate was accepted, numbered, applied to the application, or built in the native Desktop application. Both independent phases strongly reduced broad disclosure-prune scans, but ordinary-case regressions failed the campaign's strict gate. Preserve the negative result rather than merge or retune it without new evidence.

- Desktop base: `640c101dd84a7333fa5d7c69e92f236d7501d243`, production path `src/ui/motion/disclosure.rs`, exact preimage `7a23a62a8a59958728650ebd5da6b82a680f2938`.
- V1: 51,212 exact map/range parity checks, 10 timing/count scenarios, final HOLD.
- V2: 51,224 exact parity checks, 13 scenarios, final HOLD, independent alternative to V1.
- Source-linked fixture uses deterministic clocks and a window-global adapter. It measures the extracted disclosure phase and exact scan/predicate counts, not native screen, frame scheduler, whole-app CPU, FPS, RSS, or PSS. The separate native-fixture patch was never built/run.
- Prior merged summary: `research/architecture-500/findings/20261231-native-and-ordinary-holds.md`, Git blob `5bcd0ea0ada915817bf79d0ceaac31ec921cb8fe`, section 2, PR #3214.

## Evidence layout

`v1/` and `v2/` contain exact source candidate patches, variant-specific bodies, raw System timing and Counting logs, and reports. Identical helpers, old phase, unrun native fixture patch, and build receipts appear once in `shared/`. `shared/motion.rs` is the exact tracked source from the base commit; it was previously included by a machine-local path.

Only machine-local include paths and the V2 report's reference to V1 were normalized. The shared portable build recipe preserves the original compiler flags, selected crate fingerprints, source and mode but accepts explicit toolchain/artifact locations. `MANIFEST.json` records each original relative label, byte count and SHA256, the stored derivative SHA256 where applicable, and the excluded ELF's identity by hash and size. The reports still quote original artifact hashes.

`DEPENDENCIES.json` records the independently checked current cache artifact, dep-info, Cargo fingerprint and lock closure for the exact original recipe. These are current rehashes, not retrospectively claimed historical link-time measurements. No dependency binary, executable or compiler is included.

## Reproduction (not executed as part of this preservation)

With the explicitly verified Rust 1.100.1 compiler and pinned Desktop artifact root, an isolated authorized build may invoke `sh build.sh v1 system` or `sh build.sh v2 counting` after supplying `PRUNE_RUSTC` and `PRUNE_TARGET_BUILD_ROOT`. Use one link at a time, preserve the raw original records, and choose fresh independent timing/process conditions. The portable build recipe is not an automatic task, and the derived fixture has not been relinked.
