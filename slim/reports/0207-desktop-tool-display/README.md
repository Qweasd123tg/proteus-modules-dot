# Desktop: retire the unused headline and per-file card model

**Result: 46/46 isolated native Rust tests passed, 0 ignored.** No GPUI, full Desktop build, frame-time or memory claim. This is a reduction in source and maintenance surface, not a claimed runtime optimization. The old implementation was private and had no production call site.

Desktop `19d44da359ef4827deb4bca2c02649a86b19e731`, source audit at Dot `6c9cf60f5fb84888f2c1ed37024b52d86adac0f6`, native gate at `4053f93300da73e490f0c7eef1060fd6d1792f4f` (#0206 touches only the Git extension). Candidate SHA-256 `19c1088f6832d32b1bf128305de435d4c3ab3f2d081b0eab05518b3e7a3e1fc8`.

| Files | Before | After | Net |
|:---|---:|---:|---:|
| src/tool_display/mod.rs + patch.rs | 612 | 259 | −353 |
| src/tool_display/tests.rs | 355 | 377 | +22 |
| README.md | one description | one description | 0 |
| Total code + tests | 967 | 636 | −331 |

## Ownership verified at the base

- `src/main.rs:24,33` privately includes `tool_display` in the unpublished binary (no src/lib.rs) and aliases the existing `proteus_diff` as `diff`. The module's old `pub use patch::{...}` is internal to that private module. The only wildcard in it is `use super::*` inside tests. Two source wildcard re-exports are unrelated, `advertised::*` and `proteus_terminal::*`. The two local macro_rules declarations are palette helpers. No macro_export, generated include or build.rs generation for these symbols. Whole Desktop Git tree (1,747 tracked blobs, all present; 1,423 Rust files) was searched including vendor, tests, docs, scripts, examples and build metadata. See `source.json` for the exact outside matches and test-name mapping. No export or production use of `headline`, `Headline`, `PatchFile`, or their formatting pipeline. Historical Dot proposals that benchmarked the old header on earlier pins do not create a runtime API for this binary.
- The tool header in `src/ui/chat/tool_row.rs:156–181` uses `display_name`, elapsed time and `PatchStats::get`. The tooltip in `src/ui/chat/tool_hint.rs:61–95` renders bounded argument previews itself. The card in `tool_row.rs:406–417,484–516` takes the patch source, actual plan steps and source argument key, not a formatted headline. Copy uses `BlockPart::source` at lines 58–68.
- `src/ui/chat/requests.rs:196–210,447–465` is untouched, as are `subject_key`, its selection helpers and `patch_text`. The UI still takes the original patch, precomputed preview or original argument as before. No edits to the approval or execution route. The cache, effective argument selection and displayed patch eligibility also remain untouched.
- The interactive diff is `src/ui/chat/thread.rs:535–587` → `src/ui/diff/mod.rs:132–143` → `crates/diff/src/{lib,parse}.rs`. It is **not** the obsolete full file list used by headline. Two existing tests now inspect this real card parser via the existing `crate::diff` test path, without a new production dependency. The malformed leading move intentionally becomes an extra orphan block in the actual diff; it is not counted by the compact counter.

## Why the compact scanner is equivalent

Both versions iterate Rust `str::lines`. The old compact counter had no value until the first exact add/delete/update file prefix, including its trailing space. After that every line starting with + or - counted, including +++/---, repeated file sections and material after an end marker. All control headers, moves, hunk markers and markers skipped by the previous iterator start with * or @, never a sign. A subsequent file did not reset the total. The replacement finds the same first prefix and counts signs on the remaining lines only. No path/body/operation, trimming, file count or diff-parser semantics are required. No header means None; no edits after a header means Some((0,0)). `patch` still takes precedence over `input`, even when null or blank.

The 14 tests remain 14, re-targeting obsolete labels, clipping and concatenated move captions to live APIs: names, original argument keys/values, block borrowing, path boundaries, ordered complete plan steps, counts, real file status/path/clipboard bytes. The 13³ ordered combinations use hand-tagged expected effects, independent of parsing. Production bodies of 10 helpers are byte-for-byte identical; hashes in `source.json`. No claim that obsolete caption-only strings or the obsolete parser's handling of malformed data are part of the live UI.

## Source and native checks

The isolated index and checkout accepted and reversed the patch, restoring base tree `7263be5312d7a8c8c79ccb8dce9ed6bd7b8b20db`; candidate tree `ac9f92576be0127cc1a8267b0b0a3582a734b49c`. Verified whitespace and rustfmt. No current Dot slim/ready patch touches these Rust paths. Both orders with #0167 and separately with the storage README patch produce the same trees and reverse to stock.

Use the two included fixture files and source.json with the candidate patch (path need not have this name). The default mode only materializes pinned sources in a disposable directory and checks application/reversal. It does not run the Rust code.

```sh
python3 verify.py /path/to/Proteus-desktop candidate.patch
```

To repeat the narrow native gate supply matching Rust 1.100.1 serde (derive) and serde_json rlibs and dependency search directories; repeat --dep for distinct directories.

```sh
python3 verify.py /path/to/Proteus-desktop candidate.patch --native \
  --rustc /path/to/rustc --serde /path/to/libserde-HASH.rlib \
  --serde-json /path/to/libserde_json-HASH.rlib --dep /path/to/deps --out tests.txt
```

Native results in `tests.txt` (SHA-256 `97e1c177c1db4e60f5810cad4185ed966400eac3ad55656bac1057252bbcb8de`) include all 46 tests: 14 original + 14 retargeted + 16 unmodified diff tests + 2 independent fixtures. `oracle.rs` checks old full + old compact + new compact against prior-tagged input effects on 13⁴ × 4 line-ending variants (114,244 generated runs, not unique strings), 10 explicit edge cases and one large Unicode patch. The other fixture checks 612 combinations of labels, selected keys, ordered arguments, path previews, raw patch selection and plan steps. All passed under rustc 1.100.1 (20ddd0171 2026-11-25), edition 2024, -Copt-level=0, -Ccodegen-units=2, -Dwarnings. The test binary included both exact versions of tool_display and one unmodified copy of the real diff crate as a module. All build products were temporary. The HOLD and no-compilation fields in `source.json` describe the preceding source-only audit, not the subsequent native run recorded here. Original dependency adapters, UI rendering, GPUI and the complete Desktop binary are outside this narrow gate.
