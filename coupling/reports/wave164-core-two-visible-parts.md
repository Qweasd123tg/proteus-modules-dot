# Core Contracts: avoid the temporary slice list for two visible parts

Base: `Proteus-harness/Proteus-core@7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Deduped against `Qweasd123tg/proteus-modules-dot@b1c71707169a147421101ce109b7c6869e52e1c5` (no ready Core patch for this source file or helper). No upstream writes.

`CanonicalMessage::{display_text,reasoning_text}` project separate channels through the same helper. For exactly two visible fragments the old helper first allocated a temporary Vec of borrowed string slices, then allocated the final text. Join a two-element stack array instead. Empty and one-piece projections are untouched. For three or more, keep the existing exact-size join with a temporary list. This changes neither part visibility nor metadata/roles, separator, retained whitespace, or output ownership. These routines are used by Core's model presentation; there is no change to model requests or tool execution.

## Verification

- Pinned source; forward/reverse patch checks, `git diff --check` and Rust 1.95.0 rustfmt passed.
- Isolated native Rust test executable: compiled the actual full before/after content-part modules with warmed real Contracts domain types and serde libs. **8/8**: three upstream tests on each revision, plus one differential test and one scoped counting-allocator check.
- **37,449** canonical messages (all sequences of length 0–5 over eight fragment shapes; cycling across all five roles). Both visible text and visible reasoning match the baseline and an independent oracle byte-for-byte, including opaque/signature exclusion, interleaving, Unicode, leading/trailing and all-whitespace parts.
- On exactly two visible 12-byte fragments (other hidden/blank fragments interleaved), allocator calls including reallocs **2 → 1**, requested bytes **89 → 25**. For two 512-KiB fragments **2 → 1**, **1,048,641 → 1,048,577** requested bytes. This saves the scratch list (64 bytes on this 64-bit build), NOT a copy of the entire message. Applied to the same inputs for display and reasoning. At counts 0, 1, 3, 4, 5, 10, 17 the measured allocation counts and requested bytes were unchanged. Final content, length and capacity matched throughout.

This is a local functional/allocation proof; no full workspace, GUI, HTTP, real provider, PSS or end-to-end timings.

Replay from the prepared stand:

`python3 w164-core/verify-parts.py core w164-core/ready.patch w145-core/candidate.jsonl rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc`
