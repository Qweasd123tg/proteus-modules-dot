# Cargo test: do not skip required Zig for a clustered feature flag

Proteus-desktop `97b0cf76ef8d664cb888bf399030db1a493a71ac`. Dot baseline `7062d247a1e440b81baaac73bd2a8c5e2ee8512e`. Applies standalone and after #0597+#0648 (those concern output flags, not features). #0461 is already integrated upstream.

**Problem.** With defaults disabled, Cargo accepts `-qF=ghostty-vt` just like `-q -F=ghostty-vt`, but the test wrapper only noticed the latter. On a machine depending on the wrapper-managed Zig, the build could die looking for Zig despite selecting precisely the supported feature. Unclustered syntax and the normal default build were already fine.

**Change.** For feature discovery only, recognize the no-operand short Cargo switches `q/r/v` preceding `F`. Features are still resolved from the same manifest, and only before the first libtest `--`. No Cargo argument, feature, package selection, check, Zig version/hash decision, publication or rollback behavior is changed. A literal `F` in a package operand is not treated as a feature flag.

**End-to-end fixture.** Ran the Desktop `scripts/test.py` entry point against a tiny Linux workspace with Cargo/rustc 1.100.1. With no Zig on PATH or in the environment, the feature-gated build script runs real `zig version` and checks 0.17.0. Asset setup used a previously installed managed-path Zig, an inert local archive with its own correct fixture digest, and an empty fixture Zig package list: zero downloads; not a Ghostty/GUI build. The fixture has two Rust crates connected by one local path dependency and no registry dependencies.

After `--no-default-features`, stock returned 101 (Zig not found) in all five cases: `-vvFghostty-vt`, `-qF=ghostty-vt`, `-rF terminal` (local alias), `-vF proteus-native/ghostty-vt`, and `-qFother,terminal`. Patched returned zero and the native test observed the feature enabled in all five. Unrelated `-qFother` stayed disabled/green on both; the unclustered positive control worked on stock. Cargo target outputs were cleaned after verification.

**Checks.** From `scripts`: `python -m unittest test_release_desktop_toolchain test_release_runner_selection test_release_cargo_binary test_release_terminal_toolchain`: 102/102, and 104/104 after #0597+#0648. The new focused test fails on stock for five false-negative spellings, then passes. `git diff --check` and application to a fresh sparse checkout passed. No release, native window, CPU/RAM or compiler-time benchmark claimed.
