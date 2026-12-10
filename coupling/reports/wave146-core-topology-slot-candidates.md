# Use the same module lookup for topology diagnostic tables

Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; Dot dedup `d76aa77643061e5e994885f028eaa597348bdf23`. Prior #0475 bounded lookup only in the diagnostic map. This patch targets the independent module-source lookup in **plain-text and Markdown active-slot tables**. Core typically emits modules grouped by slot, but external snapshots do not have to be sorted.

- The two tables used to search the entire module list from the beginning per active slot. Reuse the map’s allocation-free range lookup. Markdown shares the same group-order check with its embedded map and second table. Each visible slot still uses the first matching module in the original order. Unsorted inputs use the old linear scan. The text table uses a direct scan for small catalogues (≤32 modules) and when fewer than two slots have an active selection.
- Only the report formatting and private helper interface change. Slot ordering/duplicates, hook alternatives, missing/dash/unknown labels, registry and activation are unchanged. No dependency, cache or persisted index.
- Exact renderer submodule compiled in isolation with the real warmed proteus-contracts DTOs, Rust 1.95.0, optimized. 12/12 existing tests pass on stock and 12/12 on candidate, plus one differential test (25/25 combined), twice. Extended one existing cross-order check. For 1,536 normal synthetic DTOs per run, all three complete outputs (table, map and Markdown) matched byte-for-byte, 4,608 comparisons. Includes absent active choices, arbitrary duplicate/unsorted entries, Unicode, empty inputs, different display orders and stable tie ordering.
- Two independent local runs; each time is the median of nine alternating A/B batched samples of *rendering the complete string*. Synthetic, not CLI launch or application latency:

| Grouped snapshot | Render | Stock → candidate, run 1 | Stock → candidate, run 2 |
|---|---|---:|---:|
| 8 active slots, 24 modules | Table | 1.38 → 1.37 µs | 1.41 → 1.40 µs |
| 16 active slots, 128 modules | Table | 4.95 → 3.94 µs | 4.67 → 3.92 µs |
| 64 active slots, 512 modules | Table | 58.63 → 18.25 µs | 49.32 → 17.87 µs |
| 64 active slots, 512 modules | Markdown, including map | 211.71 → 186.10 µs | 212.05 → 164.34 µs |
| 256 active slots, 2,048 modules | Table | 807.82 → 79.81 µs | 685.14 → 75.06 µs |

Countercase: for 256 slots / 2,048 modules with **zero or one active** the extra active-row check adds ~0.15–0.20 µs (stock ~1.60–1.68 µs). Unsorted module inventories keep full scans and have no guaranteed speedup. No whole-application benchmark, PSS, network, GUI, or full Cargo build in this wave.

Reproduce: `python3 verify-topology.py CORE_GIT_SOURCE PATCH FROZEN_CARGO_ARTIFACTS_JSONL RUSTC_PATH`. Only a temporary build of the exact pinned renderer and its tests is produced.
