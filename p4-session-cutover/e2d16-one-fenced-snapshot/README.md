# P4 / E2d16: Verify selected pending progress once

Previously, promotion acquired the receiving writer by verifying its complete
prefix, opened a read/write SQLite connection, and then separately reverified
the same prefix for projection. Now it acquires the same existing scoped lease
and uses one read-only pinned snapshot to check admissions, facts, the exact
first/last pins and literal terminal records. The opaque receiver fence survives
through the stock compare-and-set, even after SQLite closes. The lock file can
still receive ordinary PID diagnostics, and SQLite can manage WAL sidecars.

No change to the selected identity, guards or release order, canonical data,
process wire, configured permissions or default writer. This does not wire
the ordinary chat through the migrated writer or prove crash recovery.

The A/B trace counts admissions/fact verifications and terminal-body prefix
scans independently, during only the pending selected-prefix proof and for
the identical JSONL/SQLite fixtures at successors 2 and 3. It does not count
SQL statements or all work in Finish, promotion or reopen. No app latency,
PSS or IO timing claim. Instrumented builds are not shipped as part of the
production patch.

Apply 0001 to Modules production
`d0200414e6c4b310b3fa7a2b64bbff3b0958e4f6` for
`35d9b739691a4253fcb229935333e40b214c27d5`. Apply optional 0002 after the
existing E2d13–E2d15 fixtures and 0001 (tree
`fa2f8e4ee2378fc8d77d93e9e6f9ce1157764774`) for
`b475f7908a612d90ad3cf306aa6ec5816104c375`. Forward and reverse checks passed.
The exact library and test executable built; six focused tests passed. Each
donor fixture checks that the same receiver slot cannot acquire a second
writer lease within the pending proof or after CAS until the guard drops.
It can acquire that lease again immediately after drop.

All four isolated trace windows confirmed admissions/facts 2→1 and terminal
prefix scans 2→1, with the unchanged E2d15 witness cases and no new diagnostic
counters in the candidate. Both traced donor tests succeeded in each build.
