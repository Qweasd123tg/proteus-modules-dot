# ARCH162 · Core: one column separator for diagnostic tables

Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot `af6b6c9b5232430dd5ae8db1f58c8addc67c7fe3`. Original working trees and remotes untouched.

The fixed-width CLI/topology formatter had the same between-cell separator rule in both the text rows and the dash rule plus a separate numeric value in the UTF-8 reservation. Use one separator and one private traversal that inserts it between columns; derive reservation bytes from the same string. The text and rule callbacks still own their distinct rendering, and the two necessary row passes remain. **+18/−9 = +9 lines**, one production file; removing duplicate layout authority, not a LOC reduction. No changed diagnostics, interfaces, user data, scope or permission paths.

## Native A/B

Pinned Rust **1.100.1**, direct std-only `rustc` (no Cargo build). Compile the exact production `diagnostic_table.rs`, the closed `render_table` function extracted verbatim from `main.rs`, and the actual topology table plus adjacent helpers extracted from clean Core and the #0755 stack. The topology DTOs are local fixture types; the full CLI executable is not run. Run stock/candidate on both trees in forward and reverse experiment order.

Per variant:

- **9,216** table/CLI cases against an independent padding oracle: zero through 17 columns, empty/uneven row counts, preallocated and embedded buffers, UTF-8 and control characters.
- **34** exact iterator order traces: clone, width pass, reservation length request only for an initially empty destination, and original emission pass.
- **192** actual topology renderer fixtures via synthetic DTOs: small/large sorted and unsorted catalogs, duplicate/absent module IDs, active slots, tools, warnings and Unicode.
- One additional long multi-byte case. For fresh independent tables, the oracle also requires a single exact allocation, and the binary trace records final capacity, alloc/realloc call counts and requested bytes for every table/CLI/topology result.

The streamed wire trace (output bytes plus capacity/allocation observations) agrees exactly: `984d776b92dec674e0b58ec029b9f4ecd4ef724858c6b029a71aab8d7ed0c6fe`. Independent mutations dropping divider separators and undercounting the separator in reservation both fail. This is not a speed or whole-application memory claim. No full Rust build, HTTP, GUI, or real provider states tested.

```sh
bash run.sh stock chosen stack-stock stack-chosen
# The temporary std-only executable is overwritten per variant and cleaned at exit.
```

## Exact Git proof

`verify.py` checks the prior patches at the pinned Dot SHA, uses an isolated temporary index, and verifies both candidate orders, whitespace, exact blobs/modes and reverse trees. All **18** pairs are in `trees.log`. The 57-change Core stack includes #0726/#0729/#0735/#0741/#0747/#0755; #0631 excluded; #0693 uses the compatible variant after #0682. Optional H/B/O fixes stay separate.

| Core variant | Before tree | With candidate |
|---|---|---|
| Stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `e2dc6b252786812a10bc0096ce212eeed3802e56` |
| Full stack through #0755 | `3b90abf6229db32ce3f11f2f3dfa77f6debb0ea4` | `2b868a167a65c4c529f843c52543d815ff966088` |
| With optional H/B | `c4982b9d7b46dcca46251c839bd4b72439ae3fba` | `a295444b914046f8a04021cf3d27df9caa2f6625` |
| With optional H/B/O | `a30218c718e49166df27a99307548637b82a12a0` | `9593fb40c7f4084d8aa363299ddd26adc9b1346f` |

Before tests, two idle source slices from my earlier wave were verified file-by-file against Git trees and removed as 598,016 reproducible allocated file bytes. See `regenerable-cleanup.json` for exact restoration. Current receipts and this small lab remain; scratch is net negative. The post-build native fixture occupied 536,576 bytes before temporary cleanup; no resident Cargo target was touched.
