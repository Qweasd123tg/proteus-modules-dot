# B92: retain one exact-size Mermaid edge line, not two

**Ready**, only the passive `render_topology_mermaid` projection used by CLI inspect and the HTTP diagnostic topology view. Base Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`; queue `b92start-core.index`.

The renderer cloned two node IDs per edge, built an escaped line through a growing temporary, cloned that whole line for deduplication, and copied it to output. Borrow the node IDs, build the same line with exact capacity using the escaped label byte count, and write its bytes to the output before passing the owner into a vacant ordered map entry. This keeps exact line-based deduplication including aliases, equal escaped strings, empty vs absent labels, synthetic vs snapshot duplicate edges, original selection and emission order. The local dead arrow switch had only false callers; visible arrows are unchanged. No graph topology, execution, permissions, tool capability, escaping implementation, DTO or transport behavior changes.

- `./run.sh` executes exact old/new renderers and existing helper with the real Contracts topology types; **7 native tests** (including both original quoting tests per variant). **250 byte-identical varied graphs** plus explicit first-occurrence test for duplicates, missing endpoints, alias/no registry, literal punctuation/Unicode and raw whitespace. The renderer has no fallible IO or changing rejection path. `rustfmt --edition=2024 --config skip_children=true --check candidate.rs` passes.
- This removes a true line ownership copy. Do not use the direct-move-only variant: moving the old format buffer instead of its exact clone retained 104 KiB more on the 2,000-tool fixture. Exact capacity eliminates that regression without another pass over text.
- 18 interleaved pairs around the isolated renderer, not whole process:

| Rendered edge attempts (includes synthetic config edge) | Allocations | Gross allocated bytes | Local peak bytes | Median (µs) |
|--:|--:|--:|--:|--:|
| 17, 16 tools | 373→289 | 26,055→22,880 | 9,718→9,644 | 24.57→20.05 |
| 321, 64 tools, 5 repetitions | 3,230→1,626 | 162,575→99,652 | 23,350→23,276 | 195.38→138.33 |
| 2,001, 2,000 tools | 35,548→25,544 | 2,160,819→1,755,186 | 743,722→743,644 | 2834.63→2295.91 |
| 10,001, 2,000 tools, 5 repetitions | 99,548→49,544 | 5,093,419→3,065,486 | 743,790→743,712 | 6946.56→5113.94 |

Timing range overlaps except the dense repeated fixture. Peak allocation is essentially unchanged; this is not an application memory/latency claim. No full build, live HTTP, Mermaid engine render or publication. No other queued patch owns this file; `./coapply.sh` checks standalone and strict exact queue using the disposable Git index/object store.

Queue: 38fe4065943207b77e30a4ebd7bef8b155699514 → b6723684d9f8500901e8cd94da3972331135fea1.

Применение: git am 0001-core-own-mermaid-edge-line.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 6e40ce2efe616a60e93ed459de2ee2382f326253
Дерево: 189b41c4ddb14e6b519609ad62e6b0c4da99ba45
Компонент комплекта: core
