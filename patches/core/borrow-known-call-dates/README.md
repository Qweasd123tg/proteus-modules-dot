# B74 Core: borrow the ID on repeated transcript call-date facts

Exact base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. In the settled transcript timestamp collector, Request/Resolve/Effect/Result and canonical parts previously constructed another owned key even when the first journal date was already present. All three insert sites now share a borrowed hit check; only the first occurrence allocates. The key is the existing CallId alias String filtered with the same &str equality used by date lookup. First occurrence, wall-clock backsteps, global pre-frontier call dates, canonical and hosted rows, message/part indices and exact scan/validation errors stay unchanged. A new key takes another lookup; timings for all-distinct cases overlap. No changes to the journal or runtime and no new dependency.

Reproduce with `./run.sh` and `./coapply.sh`. Exact before/after timestamp source embedded in the actual scan renderer, with inert journal-record fixtures and no storage service calls, using matching warmed Contracts/Semantics libraries. 40 tests passed, including 400 paired transcript bytes/errors/scan counts across old/new with all four late read failure stages, original root/call dates and live exclusion, 12 index allocator pairs and 4 deserialize+render allocator pairs. Standard validation ran for requested/resolved/effect/result lifecycle fixtures; the repeated inline call fixture is renderer-only. No full Core/HTTP/Portable test.

At 4,000 IDs appearing four times each (26 bytes per ID), isolated index allocations 16,012→4,012, gross 956,732→644,732 B, median 1.454→1.185 ms, peak unchanged (498,746 B). In decode+render with 2,000 IDs and four facts, 6,000 fewer allocator requests and 156,000 B less gross allocation, unchanged peak/retained bytes. Full decode+render timings overlap (179.1→178.1 ms median here), so no measured end-to-end acceleration, peak RAM or RSS claim. No payload, visible bytes or public contract change.

Strict standalone, #1476+B66 both orders, and B74 projected queue checks passed; recorded in coapply.log. Work not published by this lane.

Применение: git am 0001-borrow-known-call-dates.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 5b35e1d74189d1435ae2c0a865ee0478ee7e1bdf
Дерево: d3810096731b3b71c75672599850ec66fec4b96e
