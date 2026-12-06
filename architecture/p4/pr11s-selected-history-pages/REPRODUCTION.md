# Selected history paging, PR11s

Overlay the four files in `reproduction/` onto a working PR11r local
reproduction tree (including its inherited PR11q and WAL oracle helpers).
Use the same opt-in synthetic JSONL and SQLite donors, exact Modules and
reference ELFs and arguments from PR11r, but pass the exact PR11s Core libtest ELF
and SHA-256. The launcher name stays `run_listener.py`; the two cohorts should
finish before running `summarize_async.py` against the private output folder.

For each cohort, two accepted `/send-async` calls produce settled history
revisions 2 → 3 → 4 (2 → 4 → 6 rows). The external TCP client compares
`/history/page` to the confirmed `/history`, canonical conversation, and SSE.
It checks all 15 named offsets, zero/end, out-of-range, duplicate/malformed
parameters, stale tokens, and exact alias/auth/origin scope. The native runner
independently confirms the external page-content hashes. The inherited cold
oracle checks the copied, closed SQLite image including uncheckpointed WAL.

Only the final redacted index is suitable for a public attachment. Private
runner logs, ready files, raw donors and database copies are not included.
The real TCP fixture never has over six rows; 50-row disjoint pagination
requires separate native unit evidence, not this wire test. The runner does not
exercise a graphical client, the stock daemon, or unconfirmed/crash races.
