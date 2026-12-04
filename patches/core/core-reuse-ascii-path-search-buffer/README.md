# Core workspace search: reuse ASCII folding storage, release candidate dedup before metadata I/O

Exact owner: Proteus-harness/Proteus-core `339d1582ac9b197b5c83e000545daf628b0e1bef`. From that tree: `git apply --check candidate.patch && git apply candidate.patch`.

The fuzzy scorer already borrows lowercase ASCII paths, but scores mixed-case ASCII paths and unique parent paths by allocating a temporary lowercase string. Reuse one scratch buffer for the search instead. Only ASCII takes that path, so byte offsets stay correct and Unicode still uses the original contextual case mapping. The original paths, ranking/tie-breaks, result cap, truncation, dedup logic, candidate ordering, and metadata requests all stay the same. The dedup index and scratch are no longer kept while collecting visible results from the ranked heap.

**Verification.** Native Rust A/B of the exact workspace-search file and the actual query and Git listing/parsing routines. The Git subprocess boundary uses local Git against an empty disposable workspace; the lstat wrapper records orders while forwarding to the filesystem for parity, and uses an inert existence fixture for timing. 11 tests passed, including original Git cap/ignore tests in both builds, 55,660 identical scores, and 22 byte-identical ranking/metadata-sequence cases. Includes duplicate file+directory paths, missing tracked paths, broken symlinks, reversed list input, a pre-truncated listing, Unicode combining-dot case fold and Greek sigma, and ASCII case normalization. No network, real user project, GUI/Portable, or full Core test suite.

| 30,000 paths (10,000 unique parent paths), search `report` | Old → new |
|---|---:|
| Mixed-case temporary allocation requests | 42,571 → 2,574 |
| Mixed-case gross Rust allocation bytes | 3,588,424 → 2,472,964 |
| Mixed-case isolated rank median | 7.4125 → 6.4825 ms |
| Lowercase isolated rank median | 6.5105 → 6.494 ms |
| Live bytes just before first metadata probe, both inputs | 1,366,578 → 1,048,722 |

Fourteen A/B pairs per case, alternating order after warmup. Middle half ranges: mixed 7.203–7.915 → 6.201–6.695 ms, lowercase 6.275–6.714 → 6.193–6.739 ms. Lowercase allocation requests and gross allocation bytes are unchanged; stage peak is ~26 KiB lower. The mixed-case peak is 1,392,888 → 1,366,594 B because the old lowercase allocations are short-lived. This measures ranking, not Git listing, disk search or app PSS/FPS.

Patch SHA-256: `4f6fcd09348a30c12732734769dffbf0be149300e789d38246dcaf3ecb658740`; standalone tree `b660d5adc3a4294431ec159f7e1e965a5a7995ad`; exact B143 Core coapply forward/reverse yields `93ab455e6cb11218022150972096e00a47be4a12`.

Применение: git am 0001-core-reuse-ascii-path-search-buffer.patch
База: 339d1582ac9b197b5c83e000545daf628b0e1bef
Коммит: 8a4b808bd2deacd0673174dd753bfa5272b0c97b
Дерево: b660d5adc3a4294431ec159f7e1e965a5a7995ad
Компонент комплекта: core
