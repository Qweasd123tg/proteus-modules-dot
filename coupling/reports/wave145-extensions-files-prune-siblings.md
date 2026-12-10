# Files: prune a wide listing once for many open siblings

Target: Proteus-desktop-extensions `ae71d632df28529516de7e886ac72f80bac494a1`. Checked Dot through `d52ce43d2ec62e43c2f03190f173887729f2b9a6`. Patch SHA-256: `0640b45a8928aa98b0e3c698dbfa4a8dd6e562ba039285b984bf5d8ff4257754`.

After producing Files rows, `Project::prune` checks each expanded path against its parent’s directory listing. Many expanded siblings repeatedly walk the same wide list. For a complete known listing with ≥16 rows and ≥16 expanded siblings, scan once and borrow only matching directory paths for this invocation. Stop if every sibling was found. Other cases use direct lookup. A missing, failed, or truncated parent does not prove a path disappeared. Listings do not persist any additional index and no requests, IPC or SDK fields change.

Native synthetic measurements of **prune only**, Rust 1.95.0 `-C opt-level=2`, median of five batches per case, 200 calls/batch (5 for 4096 open). The listing and expanded state are populated before timing. File-dominant cases have exactly the requested sibling directories among ordinary file rows:

| Listing rows / open directories / placement | Baseline | Patched |
|---|---:|---:|
| 512 / 256, start at row 200 | 304 µs | 130 µs |
| 4096 / 256, last | 3086 µs | 130 µs |
| 4096 / 4096, all directories | 30.08 ms | 2.02 ms |
| 32 / 1, first | 0.105 µs | 0.114 µs |

The crossover depends on where the matches appear. **Also measured an all-directory 1024-row listing:** 16 siblings at the end: 51.5 → 25.1 µs; at the front: **1.94 → 8.29 µs** (extra indexing work). All-directory 512 rows, 256 open: front 119 → 131 µs; back 325 → 136 µs. This is not a general FPS, startup or RAM claim.

- Original package native Rust tests 59/59; patched 60/60. Regression mixes multiple wide parents, missing entries, file/directory distinctions, foreign-parent aliases, unknown and truncated parents. Stacked with #0536 folded row fix: 61/61.
- 96 actual Files tree widget payloads **and sorted open states** matched byte-for-byte (7,508,452 bytes, SHA-256 `b3407a7259b92b521a80b8dcc268d8016dc294bbbb77a1073b71bae4db9f4d87`). Mixed listing order, rows removed/changed to files on refresh, complete/truncated, 4/15/16/17/32/64 siblings, repeat renders.
- Exact pinned package code/SDK with local synthetic listings; production binary compiled with warnings denied, the stock unit suite has its existing temporary pointer warning. Strict forward and reverse apply checks passed. No real filesystem/provider, GUI, full Cargo workspace or portable build. Stock rerun: `cargo test --locked -p extension-files`.
