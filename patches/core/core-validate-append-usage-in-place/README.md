# Core: validate the append base without retaining its old usage ledger

Base owner: Proteus-harness/Proteus-core `339d1582ac9b197b5c83e000545daf628b0e1bef`.
Apply from Core: `git apply --check candidate.patch && git apply candidate.patch`.

Both append publishers immediately replace the old usage report with their current report. Previously they first allocated and filled an entire typed copy of the old ledger, keeping it through append preparation. The new append-only reader consumes the existing owned JSON request array, checks every row through the unmodified `ModelRequestUsage` deserializer in the same order, and drops each typed row instead of retaining it in a Vec. It then checks the original envelope (all fields, report identity, source and section inventories) through the existing typed header and matching code. Non-object usage encodings go through the original full decoder. Missing/malformed fields and malformed late rows are still rejected. The previously owned HTTP/history headers, on-disk format, journal, permission checks, reads/writes and cache fallback sequences are unchanged. B142 touched only the history read path; the append optimization applies independently.

Native A/B compiles exact old/new header logic, real DTO and section validation, plus an inert cache response boundary. **16 tests** passed, including **101** byte-identical reconstructed headers, admission/rejection outcomes and ordered reads. This includes malformed late usage fields, missing required row fields, incorrect usage identity, invalid other sections, and supported legacy positional JSON shape for a usage object or individual row. The fixture substitutes the same fresh report in both headers. No full workflow, writer, networked Core, or Portable benchmark.

| Old ledger rows | Append-base read stage peak old → new | Gross stage allocations old → new |
|---:|---:|---:|
| 0 | 793,306 → 793,306 B | 844,400 → 844,400 B |
| 16 | 796,810 → 793,306 B | 883,936 → 880,864 B |
| 4,096 | 10,745,868 → 9,962,752 B | 10,965,616 → 10,179,184 B |
| 16,000 | 38,137,164 → 37,091,968 B | 44,647,984 → 37,308,400 B |

The stage table includes delivery of a cloned synthetic cache Value from an inert store (not an IPC/PSS figure), 2,500 tool keys and a 385-row history index. When the already owned response Value is staged before measurement (4,096 ledger rows), typed read gross allocations are **1,002,884 → 216,452 B**. Eighteen interleaved pairs for the isolated decoder show median **6.2115 → 6.099 ms** with overlapping quartile ranges. No robust latency claim. No change to size of the backend-returned JSON.

Exact patch SHA-256: `97be0a2bccec090f0f2fec826b7ea545209e614823ed0d6dc22f412ff9278945`; strict standalone application produces tree `4e299983cfe6b7da7e410d364a9a298e47cc644f`. Both orders against the supplied B142 exact queue produce `b87ea798a15a43418f6d077e0a0c95dd069155ee`.

Применение: git am 0001-core-validate-append-usage-in-place.patch
База: 339d1582ac9b197b5c83e000545daf628b0e1bef
Коммит: cd1a058a1b2b9022904d7aad59269002ea858229
Дерево: 4e299983cfe6b7da7e410d364a9a298e47cc644f
Компонент комплекта: core
