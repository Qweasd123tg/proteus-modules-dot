# Adopt a wholly replaced blob inventory without rebuilding it

Modules `da2899f32b4f15811c509d261d78d6f4717ea643`; locked Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Dedup at Dot `dee7743f3ec5b362247a743ca746d9a4fa054ec3`. Original durable.rs SHA-256 `68245e337c9381075702511c060a251342ef17d7221f30b71ceb48787dfbfefd`.

When catalog replay runs outside the writer lock, the second filesystem scan checks whether the session's blob inventory changed. If **no previously known path was seen**, the scan's change map is already the complete new inventory. After the entire scan succeeds, move that map into the result rather than cloning every disappeared key for a removal loop and reinserting every new key into another tree. Both sets empty is still unchanged. One surviving key (even with a different stamp) uses the normal incremental algorithm. Directory entries count as paths, so a surviving common shard directory prevents the shortcut.

The old lookup index is still constructed. No disk reads, stamp comparisons, caps or cancellation checks are removed. Interrupted scans never publish partial state. Ordinary stable and partially changed inventories show no allocation saving in this measurement.

## Verification

Direct native Rust 1.95.0, x86-64 Linux, `opt-level=2`. The exact pinned FileStamp, filesystem walker, BlobRefresh, refresh operation and its two upstream tests were compiled against Cargo.lock versions of anyhow, serde, ring and tempfile. Two additional witnesses used only temporary local directories. Baseline 4/4, candidate 4/4; same 4/4 before and after when stacked on #0603 (directory buffer reuse). The patch extends an existing upstream test with empty-to-new and nonempty-to-disjoint inventories.

- 416 differential checks, including 64 old/new membership combinations, file modification, additions/removals, empty and missing roots, wrong root type and cancellation at every callback. Compared returned status, callback count and every (path, stamp) to stock on the same filesystem; a failed scan preserves the previous map. Successful output independently compared with a full inventory. Also tested a rejected child symlink and retained the stock duplicate-observation test.
- Counting global heap allocator for one real refresh, with synthetic 1,024-entry flat directories. Calls include reallocations; byte totals are cumulative requests, **not PSS or peak live bytes**.

| Initial → observed paths | Calls, stock → patched | Requested bytes |
|---|---:|---:|
| 1,024 → 0; root removed | 1,039 → 6 | 131,132 → 67,740 |
| 1,024 → 1,024; no names in common | 4,455 → 3,252 | 518,320 → 283,888 |
| 0 → 1,024 | 3,422 → 3,251 | 388,320 → 216,288 |
| 1,024 unchanged | 2,057 → 2,057 | 97,520 → 97,520 |
| One stamp changed, all names kept | 2,059 → 2,059 | 98,526 → 98,526 |

Rustfmt and direct/reverse git apply checks passed. Full Cargo, live session worker, Desktop and total runtime effects were not tested. No writes to upstream.
