# Supplement only: a single native OpenCode usage snapshot per long report row

Base: Proteus-core 2887ed94c6de0b1853da2bfcf113937bfcc73945. Diagnostic tooling, **not an architecture patch number**. No change in products, measurements, archived runs or billing. The standalone short report checks completion lazily as before. The standalone audit keeps its optional file read. No global cache.

Previously long_report.read_trial opened the same runtime/native/usage.json (1) for native transport timing details, (2) to classify a failed/incomplete pipeline in usage_completion, and (3) for audit_trial, which also reads compactions and peak provider input. A settled successful run needed (1) and (3). Each single row now starts with the same first read in the same position, passes the snapshot to both consumers, and treats the empty observation as a real snapshot rather than a signal to read the file again.

Synthetic only. The fixture substitutes three different values for successive reads. Field order below: [native reads, usage complete, compactions, peak input, credited reported input].

* First snapshot settled, second says failed, third reports a different turn: [3, false, 3, 21, null] → [1, true, 1, 8, 5].
* First snapshot empty; later data arrives: [3, true, 3, 21, 5] → [1, false, null, null, null].

These are controlled inconsistencies, not a claim that historical results were affected. The patch provides consistency inside one usage artifact per report row, not atomicity across all files on disk, and does not alter completeness rules.

Strict Git forward/reverse passed. Autonomous Python usage_report_test: 12/12 before, 13/13 after. Synthetic comparison on fixed snapshots: 864 exact serialized row/error pairs across long rows, direct usage and standalone audit, including timeout/settlement flags, missing or malformed data and timing errors. No agent, remote API, live measurement or command harness invoked.

After applying, run from examples/performance/coding-harness: python3 -B -m unittest usage_report_test

Independent checks: Python 3.12.16 and 3.13.5 each passed all 864 fixed-snapshot pairs and the 12→13 stock unit tests. Exact full Core apply/reverse through the current numbered Core series (55 numbered Core changes, with 25 prior patches on the stacked run). Final clean tree `18040bf80ce0d59c11aa6229836bac2fffdf8053`, stacked `6d16b9c32b9fd1db793a6dd56e6b6abda90c532c`. This patch is outside that order.
