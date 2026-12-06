# P4 / E2b: Open a migrated chat under its original address

A trusted host can pass a previously saved chat address and full UUID,
plus independently supplied installation and profile pins. Core checks
the effective loaded profile, asks the matched receiver worker for the
bounded verified genesis, then serves the original identity on its
protected loopback listener. The read-only selected runtime omits
ordinary session storage without altering the loaded profile, does not
select a model, and cannot admit a turn. The ordinary HTTP/CLI startup
is unchanged; no public flag or environment opt-in is added.

Apply Core patches 0001 and 0002 in order on E2a Core
`2263122e275abc9d5df6791e849affa2a99e01e3`. Build Core libtests with
`private-conversation`. Patch 0003 is test-only: apply to E2a Modules
`87d29163a4b0ee79dc5bcfdb9f1b163549278ba9`. Build the Modules
`session-storage` libtest and retain the unmodified matched E2a worker
built with `private-owner-resolution`. The controller requires exact
SHA-256 pins for Core and the fixture, plus the pinned E2a worker and
the E0b/E2a helper scripts. See `check-e2b.py --help`.

This proof uses an actual nested-role AppConfig in a sterile local
fixture, not a real installation profile. An old path alone does not
supply the full UUID. The worker still uses the existing verification
locks and SQLite opener. This does not implement a writable continuation,
advanced receiving heads, broader model/profile support, images, or
Desktop switching. P4/PR11 is not complete.

The native controller passed both JSONL and SQLite cases, each with ten
protected reads over five routes, the saved UUID, history and view intact,
two strict startup refusals, a refused send, and an ordinary sibling
open on the untouched stock protocol. All regular data files and file
inventories were identical after the runs except for PID text in three
precisely identified existing lock files per case (two stock, one
receiver). SQLite DB and any WAL/SHM bytes and paths are not exempted.
This does not claim absence of transient filesystem I/O. Five focused
Core tests passed. No full test suite or portable build was run.

Native Core result tree `d4572644833807d8856a6118fc6dae394776adef`;
test-only Modules fixture result tree
`fb209e7ad83a2efb919c72fa46f4b8185b33c220`.
