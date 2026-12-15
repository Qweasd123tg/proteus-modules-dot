# ARCH163 · Core: write topology Markdown code spans directly

Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot `428e15c875889daa53130ecc1b0e626f0f6e3c3e`. Candidate only. Original working trees and remotes are unchanged.

The production topology Markdown renderer previously built a `String` for each code span, usually built another formatted line, then copied it into the document. Code spans now borrow the value and render to the caller's writer; the heading writes directly into the final document via `writeln!`. Multi-backtick delimiters use the formatter's backtick fill rather than a temporary fence string. The exact old literal-space, all-space, longest-tick-run and delimiter rules still apply. Table-cell, plain-text and Mermaid escaping policies remain separate and unchanged. One file, **+32/−24**, source larger by eight lines but one fewer intermediate rendering layer. No model, session, permissions or protocol change.

## Native proof

Pinned Rust **1.100.1**, direct std-only `rustc` (no Cargo workspace). Compile unchanged neighboring production source files (`helpers.rs`, `map.rs`, `runtime.rs`) and the exact Markdown renderer from stock and #0762 stacks. Only the `TopologySnapshot` DTOs are fixture types; the production formatter really executes.

- **10,656** direct code spans and **1,536** full Markdown documents per variant in both forward and reverse execution order. A separate oracle checks span algorithm, document heading/warnings, punctuation and literal whitespace. Full rendered bytes and final capacities agree across all four variants: `445cf1bd710c5e75b104fc41e09eb21330b541611063f45b4d96e1f24f1c6023`.
- Five existing topology/Markdown tests pass per variant and per repeat. Independent mutations dropping required padding or using an incorrect fence character both fail.
- In the isolated span probe with an already-sized destination, **32,437 → 0** allocation/reallocation requests across the same 10,656 spans; discarded requested bytes **386,318 → 0**. Entire fixture documents perform **151,312 → 115,517** allocation requests overall (−23.7%, fewer in all 1,536). Cumulative requested bytes **17,584,818 → 16,988,763**; there are **15** fixture documents with increased requested bytes (largest increase 3,924 bytes). Final string capacities are identical. These are allocator operation counts and cumulative requests, not peak memory, app RAM or latency. `alloc-summary.json` keeps paired details.

The full CLI and API executables were not built, and no user topology, module state, real provider or GUI was accessed. Rerun with exact source extracts:

```sh
bash run.sh stock chosen stack-stock stack-chosen
```

## Exact Git proof

`verify.py` pins the Dot predecessors and compares both candidate orders, forward/reverse, whitespace and source modes/blobs in a temporary index. Twenty pairs in `trees.log`; the 58-change stack includes #0726, #0729, #0735, #0741, #0747, #0755, #0762, plus the explicit #0682-compatible #0693 companion. #0631 is excluded; H/B/O remain optional.

| Baseline | Before | With patch |
|---|---|---|
| Stock Core | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `0d82d69e6b3a00591b19b885bbac8ea6437e1c1c` |
| Full #0762 series | `2b868a167a65c4c529f843c52543d815ff966088` | `e9f84d07a3e481c374e61337410de7fb2b7ede5d` |
| With optional H/B | `a295444b914046f8a04021cf3d27df9caa2f6625` | `28a39709119fedc9e08df4213d1dadd1e4dd92be` |
| With optional H/B/O | `9593fb40c7f4084d8aa363299ddd26adc9b1346f` | `f6dd6fd8c9e40863ad17fa79b220ebe62dcc9b66` |

Before testing, reclaimed **1,196,032 allocated source-copy bytes** from my idle ARCH158/159 stack copies by checking every blob and mode against their exact Git trees. The cleanup receipt contains restore commands. Retained canonical raw clean allocator traces; the exact duplicate stacked traces, temporary mutations and diagnostic draft were separately verified before removing their copies. This lab is under 0.7 MiB persistent and net scratch usage is lower. No resident Cargo artifacts were removed; the post-build transient fixture was about 1.4 MiB and was cleaned at exit.
