# Git: build branch picker rows from cached names without staging a second roster

Base: Proteus-harness/Proteus-desktop-extensions `ae71d632df28529516de7e886ac72f80bac494a1`. Inspected fresh diff vs `9b9334bd89178befdd56abb57e3757fe5f511477` and Dot coupling series through `99bf6b3d1a3f212d5d6976e7eb3e0a946fe22cce`. Earlier #0456 changes the partial branch inventory notice; it does not remove the picker’s intermediate roster. No changes to that notice, fetches or caching.

The Git popup previously materialized a temporary `Vec<(Value, String)>` from its cached names just so the SDK could serialize the same names and labels again. The additive SDK helper `ui::string_picker` consumes borrowed names and constructs only final option rows; it shares the picker-row encoding and final envelope with the SDK’s general borrowed picker builder. The public protocol, host compatibility and existing SDK entry points stay unchanged. Every duplicate matching the chosen branch stays selected, `None` is distinct from an empty branch, and input order and both visible strings are preserved.

**Verification.** Direct native Rust 1.95.0 (`--edition 2024 -Dwarnings`, SDK HTTP feature on), real production sources against prebuilt dependency rlibs matching the pinned lock version/checksum for anyhow, memchr, serde, serde_json (preserve_order) and ureq. Baseline → patched:
- SDK: 106/106 → 107/107 (new wire-order/equivalence test for empty, unlabeled, Unicode, duplicate, absent and escaped names).
- Git extension: 81/81 → 81/81, including fake-host request and partial inventory cases. Adjacent Model: 27/27 → 27/27; Mode: 7/7 → 7/7.
- Isolated A/B: identical serialized picker bytes over 3,905 case/selection combinations and a 4,096-name roster. Concatenated output SHA-256 both sides: `d4d74d85063e3dfe0763ac3da45a934f2ec7429e7ec580ec5fb867c0a4082929`.
- In that 4,096-row probe, counting global allocator calls during picker construction only (input prebuilt; serialization excluded): allocation/reallocation requests **36,878 → 28,684**, cumulative requested bytes **2,811,111 → 2,139,333**. One output still owns one label and one value per row. This is neither whole-process RAM nor frame time; no GUI or full Portable run.
- `git diff --check` and `git apply --check` on a clean pinned export passed. Patch SHA-256: `89611b7614861ffce5776a59c7e0e42bff659324857a76b5a35ddff05d3b503f`.

To rerun via Cargo on this checkout: `cargo test --locked -p proteus-extension -p extension-git -p extension-model -p extension-mode`. For the allocation probe, prebuild names as `(0..4096).map(|n| format!("feature/{n:05}/ready-🧭-for-tests"))`, select name 3, and count allocations around only the old/new picker construction, including the old temporary name list.
