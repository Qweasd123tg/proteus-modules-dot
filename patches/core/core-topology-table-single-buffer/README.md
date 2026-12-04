# B110 Core: write topology tables directly into their returned buffer

One changed production file: `crates/proteus-core/src/core/topology_render/table.rs`.
Used by the CLI's `inspect topology --format table`; not the HTTP topology result, JSON, Markdown, Mermaid, runtime map, or topology assembly.
The old render retained the whole padded slot and tool tables and all separately formatted lines then copied them into the final joined string. It also staged a five-borrow array per tool. The new render writes the whole body into one String; tool table sizing and writing traverse two equivalent plain borrowed row iterators. Width computation is still needed before printing aligned cells. Active slot rows remain collected briefly to avoid redoing sorted slot ordering and source search. The final shrink preserves the old measured output capacities and neither trims nor normalizes content.

No change to slot display order, tie stability, first fallback module lookup, model/slot/warning inclusion, labels, column padding, raw multiline/Unicode rendering, final terminator, permission values, discovery, tool capabilities, wire contracts or error handling. Ordinary synthetic snapshots only; no execution, bridge traffic or request dispatch.

## Exact, bounded native proof

The local proof compiled exact old/new renderers + exact helpers against actual local Contracts DTO library (topology DTO source hash is identical on the previous warm and current fresh snapshots). Runs the two candidate tests and four exact untouched topology Markdown/table/map regression tests. 6/6; 579 byte-equal before/after tables including empty/default, absent/present model, tied/sorted/missing slots, first of duplicate matches, all tool flag combinations, long fields, non-ASCII/combining/astral/CRLF/NUL and intentional trailing CRLF. The compiler output linking probe is 1.66MB and removed on exit. Full Core, CLI process startup and real topology loading were not built or measured.

| Synthetic tools | Logical incremental peak bytes | Gross requested bytes | Allocation/reallocation requests | Interleaved medians before→after |
|---:|---:|---:|---:|---:|
| 32 | 9399→4352 | 18800→13798 | 49→14 | 10.85→9.16 μs; repeat 10.99→9.23 μs |
| 256 | 57264→34816 | 113257→93919 | 52→17 | 60.03→57.18 μs; repeat 61.91→59.28 μs |
| 4096 | 877740→557056 | 1732453→1467355 | 56→21 | 1242.82→1073.60 μs; repeat 1277.10→1095.83 μs |

Formatting only; timings include producing/dropping result, without active meter, in alternating groups of eight. Final capacity is unchanged at 3663/22856/351812 bytes for these fixtures. Logical Rust requested/live bytes only, not physical reallocation overlap, RSS/PSS, whole command time or runtime gains. The empty/small path is covered by parity; there is no claim that every allocator/workload realizes these ratios. The proof scripts and logs are not included in this patch package.

## Queue

Fresh Core `5c110430ce62b1e57dc700294289ca44b0a2aef9`. A local preflight validated standalone and both orders against the exact aggregate queue `.8d9ud8oh/core.index` with strict whitespace checks. Queue tree `8a5b5d6b3ca44ce243e390b99ccf2d0b2314d651`→`016a305f0bfffb308cada11c8bf6ea8044f255a8` in either order. No source checkout edits or full linkage.

Применение: git am 0001-core-topology-table-single-buffer.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 2769ceba77416dd4a127263fa3328c82f643c445
Дерево: 09508ec1befe00e5d953e7b23ea50576ac38aa93
Компонент комплекта: core
