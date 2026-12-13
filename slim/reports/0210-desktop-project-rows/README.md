# Desktop: one pass for project roots

**Narrow Rust verification passed: 24/24 tests, including 75,264 A/B trace comparisons.** No full Desktop executable, live UI or GPUI test was run. The previous implementation passed a constant false to the optional extra-rows mode, so the unused Vec stayed empty in the app. This is code and maintenance reduction, not measured RAM or FPS savings.

Desktop `19d44da359ef4827deb4bca2c02649a86b19e731` (tree `7263be5312d7a8c8c79ccb8dce9ed6bd7b8b20db`), source audit at Dot `1281aba6240041148069ad483739492e2104e14d` (#0207), native gate at `14cb771fcda9f837491cb987e25b6810a3237c2f` (#0209). Candidate SHA-256 `77c0a53b9944da48a73f38a28ca22e8e68fe31d83cb3ce8459efdbc14f0129ca`, candidate tree `7dfed4adb7e8bce38ceab0a793928d18bc1815b6`. Product lines across both paths 736 → 712 (−24); tests 248 → 253 (+5); overall 984 → 965 (−19).

## What is retired

The only production call in `src/ui/panels/sessions.rs:261–268` was `project_rows::visit(&project.rows, all, false, ...)`. Only its own test passed true. The production caller discarded the return vector and recomputed eligibility with a second counter. The old true mode put newly revealed rows in a separate list; it is **not** the actual animation path. The unrelated `project_rows` methods in the diff libraries are not callers. See `source.json` for the whole-tree matches and hashes.

Remove `src/ui/panels/sessions/project_rows.rs` and keep just a private visitor in the owning panel. It emits a root and whether it would be hidden by folding. It returns the hidden count. Neither `SessionMarks::arrange` nor its propagation of active descendants changed. The nested Codex fixture now checks both real display modes: root 7 with active child 8 stays beside 0–4 when folded (2 hidden); when expanded roots 0–7 are in order and only 5 and 6 are extra (0 hidden).

## Preservation argument

- When folded, `opening_more` is always false. Both versions show roots 0–4 and later active ancestors, hide all other roots and count only those hidden. An active ancestor after the limit never counts as a newly appearing root.
- When expanded or searching, all roots are visited. The original visible counter therefore equals the original source index. Testing that index against five and excluding the active path gives the same transition flag. Search still suppresses animation through `SessionLayout::opening`.
- The original `appearing || (opening_more && extra)` is passed to the unchanged `SessionLayout::add`. Depth-first child order, child reveal, ordinals, first match, and group assignment belong to that implementation. No pin, archive, search, motion clock, height, keyboard or focus code is changed.
- The More item is still created when not searching and either more than five roots or the remote cursor has more results. This is intentionally **not** a check of `hidden > 0`. Labels, eligibility, fade trigger, Codex page request, slot/scroll anchoring and the More action are unchanged. The GPUI tests for first-catalog anchoring, Show More and overlapping folder toggles are untouched.

## Verification

The isolated Git index and checkout applied and reversed the exact patch with whitespace checks; rustfmt passed. No `slim/ready` patch through #0209 touched these two files. The source-only status in `source.json` captures the first phase, before the native gate below. No Rust execution was needed to compare the two boolean models over 16,376 calls (lengths 0–10, every active-path mask, both expanded states and both opening/appearing inputs, opening disabled when folded). This is **model equivalence**, not evidence that the UI ran.

```sh
python3 verify.py /path/to/Proteus-desktop candidate.patch
```

The isolated Rust fixture passed under rustc 1.100.1 (20ddd0171 2026-11-25), edition 2024, -Copt-level=0, -Ccodegen-units=2, -Dwarnings. It extracts both exact project loops, old and new unit cases, the shared unchanged SessionLayout and item types, both complete sessions and order modules, tab identity helpers and ConversationSummary fields. It adds equality/debug derives to the fixture's item types. Inert activity (always None), synthetic list/cursor state and deterministic animation booleans replace external inputs. It does not draw UI, open a project or invoke transport. Passed comparisons: 7 sizes, 7 active choices (including missing and nested), 3 search modes, 128 flag combinations, 4 animation limits = 75,264 traces of project and chat items, More arguments, ordinals and first matches. Test result: 24 passed, 0 failed or ignored (20 sessions + 1 order + original and transferred nested fixture + trace matrix). The A/B test compares every field of the generated project-loop items, final ordinal and first direct match. `tests.txt` SHA-256 `c2578f444ff64c76c1d787363bcdfbd04111ec1e1a22941e5742348079ed5080`.

```sh
python3 verify.py /path/to/Proteus-desktop candidate.patch --native \
  --rustc /path/to/rustc --serde /path/to/libserde-HASH.rlib \
  --serde-json /path/to/libserde_json-HASH.rlib --uuid /path/to/libuuid-HASH.rlib \
  --dep /path/to/deps --out tests.txt
```

Supply matching dependencies (serde derive + rc, uuid serde, serde_json with preserve_order here), repeating `--dep` as necessary. The first compile could not resolve the serde_json dependency closure. Adding the existing foldhash and allocator-api2 search paths fixed this without modifying the patch, fixture, inputs or verifier. Independent mandatory UI confirmation in a configured full Desktop checkout after patching: `cargo test --locked -p proteus-native --bin proteus-native ui::panels::sessions::tests::`. The headless comparison cannot confirm pixel offsets or focus behavior at runtime.
