# Core Git log: encode ordered parents and decorations without per-entry vectors

Owner: Proteus-harness/Proteus-core `339d1582ac9b197b5c83e000545daf628b0e1bef`. Apply with `git apply --check candidate.patch && git apply candidate.patch` from Core.

The Git log route already borrows scalar fields from the subprocess text. It unnecessarily allocated a temporary vector per nonempty list of parents and decorations before serializing. Borrow the same fields and send the ordered split parents and classified refs directly into their JSON arrays. Preserve parent separators, duplicate/name/ordering handling, standalone and symbolic HEAD handling, invalid or unknown decoration handling, record limit, UTF-8 lossiness, Git invocation, and typed commit-time errors. The private DTO is only used with the existing JSON encoder; wire fields and shapes do not change.

**Checks.** Four native tests: 378 exact output/error/command-order pairs over capped, malformed, invalid encoding, detached/empty and pagination paths; 24 exact parent/decor corner cases plus a dense 500-row reply. Seven Hyper status/header/body scenarios and two direct probes match with real Git in an inert temporary repo, through the actual workspace blocking bridge and a fixture session resolver. No external communication, user data, final-installed application, or whole Core suite.

| Parse-and-encode fixture | Allocation requests old → new | Peak additional live bytes old → new | Median time old → new |
|---|---:|---:|---:|
| 50 ordinary rows | 75 → 22 | 40,123 → 35,323 | 32.06 → 30.02 µs |
| 500 ordinary rows | 547 → 29 | 490,823 → 445,895 | 331.21 → 288.99 µs |
| 500 with longer summaries | 548 → 30 | 1,246,599 → 1,201,671 | 557.09 → 548.14 µs |
| 500 dense-ref rows | 1,529 → 29 | 754,246 → 586,054 | 635.5 → 617.7 µs |

Ordinary timings are 45 alternating pairs, dense is 22 after warmup; timings are for already-delivered stdout and responses, not for spawning Git or overall app latency. Ordinary allocation rows include construction of the synthetic stdout fixture, whereas dense rows stage it before monitoring. Dense gross allocation 1,411,652 → 1,171,332 B; its IQR overlaps (626.1–642.0 old, 604.8–635.0 µs new). An earlier flattening iterator alternative regressed on the dense case and is not included; final encodes in one straight loop without buffering.

Patch SHA-256 `310eb45db374223780e7b09a648f5244f7b53cd3429ab47a74c4b01526c55b4e`; strict standalone tree `4c841a3a872710386f7f307f672ab29769de4ca9`; both orders against exact frozen B145 Core `9172feefd292eb14a7df449d5667ec6d0c2d1435`.

Применение: git am 0001-core-serialize-git-log-arrays-directly.patch
База: 339d1582ac9b197b5c83e000545daf628b0e1bef
Коммит: fc835f0c139ad7f34bf1a116bb57ad95cced518a
Дерево: 4c841a3a872710386f7f307f672ab29769de4ca9
Компонент комплекта: core
