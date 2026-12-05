# Core: write Mermaid diagnostic lines directly

Owner: Proteus-harness/Proteus-core `339d1582ac9b197b5c83e000545daf628b0e1bef`. Apply with `git apply --check candidate.patch && git apply candidate.patch`.

Full topology used temporary formatted Strings just to append graph lines and walked the tool list separately for registered/unregistered groups. Write directly into the diagnostic output and partition once while retaining the order within each group. Both topology renderers borrow ordinary labels and escape backslashes/quotes in one pass instead of making two intermediate Strings. The separate quoted-node entity formatter is unchanged. No new graph information, edge/ID changes, affected permissions, state, or I/O.

Native A/B of exact old and new renderer code, the actual unchanged runtime renderer and the real topology DTOs. 7 tests passed; 180 byte-identical whole diagrams and 1,331 exact punctuation/Unicode escape compositions, including empty/quoted labels and literal entities. Cases cover empty graphs, registered/unregistered tools, warnings, mixed slots, duplicate/missing edges and newlines. No installed GUI, IPC, or full build/test suite.

| Synthetic graph; both renderers together | Allocation requests | Gross allocation bytes | A/B median |
|---|---:|---:|---:|
| 16 ordinary tools | 465 → 244 | 27,436 → 21,440 | 34.1 → 28.6 µs |
| 16 tool names/edges with escaping | 619 → 361 | 35,519 → 25,635 | 44.4 → 37.2 µs |
| 2,500 ordinary tools | 42,214 → 22,448 | 2,103,289 → 1,700,049 | 5.318 → 5.034 ms |
| 2,500 tool names/edges with escaping | 62,051 → 37,284 | 3,804,795 → 2,837,115 | 6.327 → 5.619 ms |

20 alternating pairs after warmup, with 3 input edges per tool; this is only generation of the diagnostic text. Peak additional Rust allocations in the last row 1,194,229 → 1,186,037 B. No general FPS, RAM or agent latency claims.

Exact B146 Core both-orders tree `9d230f722c4234cbff452f9a8c1dacdf345a8a4f`, standalone `44ca016c5008fe801a9750c9c3ab69d93535b0a7`.
Patch SHA-256: `0a3771be92aa592d5c84849d95b039efb9b06d6880f8842ee595ee754e506e34`.

Применение: git am 0001-topology-mermaid-direct-writes.patch
База: 339d1582ac9b197b5c83e000545daf628b0e1bef
Коммит: 3954cb0bc467a22f317a5d0f0c71e7b5f38266a4
Дерево: 44ca016c5008fe801a9750c9c3ab69d93535b0a7
Компонент комплекта: core
