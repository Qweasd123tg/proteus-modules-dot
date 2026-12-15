# ARCH190 Storage #0924 — recognize a legacy journal path without choosing its backend

The only product caller of `BackendKind::from_journal_file_name` discarded its
`Option<BackendKind>`: a recognized basename just redirects Open/descriptor
lookup to the containing session directory. The private `is_legacy_journal_name`
predicate now performs exactly that test on `OsStr`. Two exact case-sensitive
names are accepted, `journal.jsonl` then `journal.sqlite`. The worker's selected
backend remains authoritative even when the input alias names the **other**
format. `conversation.sqlite` is not a legacy path alias.

Product +6/-16 (net -10); tests +7/-14 (net -7) while retaining the name spelling
and non-UTF-8 coverage and adding the Conversation basename to the negatives.
No UTF-8 conversion, case folding, path probing or canonicalization added.
The same parent/path/Control/identity/format/recency/last incarnation checks
run in the same order. Writers/leases, validation policy, SQLite transactions,
atomic publication, index layout, journal data, and wire schemas are unchanged.
This is a code boundary cleanup, not a speed, RAM or permissions change.

## Exact provenance

One patch on both bases: `current.patch`, SHA-256
`fcfed9905468b5bf1ca12f4f2b8f20e39d24a592f5eb7111fce65766c89a6884`.
The generated historical diff differs only in the backend file's Git blob IDs
(the same patch's full-index hunk contexts match on both trees).

- Modules current `ab511712b807cbcaf02b171f2c88e7f1fa099ab3`,
  `11d6db9db6fc6f40210194acf25e5764391cb2c5` →
  `6669a731c92194aea0941cb8ae8714a53654ad8d` → original.
- Historical Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` +
  81 byte-matched Storage ready/context patches through #0918 in Dot
  `0125b83fbd60c4d2c596d616cecbf3ccc89584c7`,
  `3e9d86326b69363335fbe71c1956cca5b5a9d85d` →
  `5efbcb13780bc8e7228da62cd7b8939c395bc776` → original.
- Both refuse a second apply without index mutation. Reverse all archive
  context files back to stock tree `ad0bb0adfe25818db4d2ce3a698869889de3d700`.
  Index proof and independent filesystem Git-tree hash agree.
- Modules lockfile uses Core SDK `4ea55a2ad91b7cdcf9e20d94cf11119c14cf5803`.
  This is not a build against the unrelated contextual Core main
  `438d692256c7ba7816752ce707d71127a6ceed73`.

## Scoped native tests

8 tests in each exact tree, 32/32 in total. Native coverage: exact path name
classification; selected vs alternate backend on directory and journal path;
ordinary descriptor/candidate versus strict catalog discovery; cold index
reuse; Writer release/reopen; only the selected WAL influences recency;
existing resident prioritization remains deterministic. No tests changed other
than replacing the parser unit assertions with checks of the predicate actually
needed by production.

## Actual legacy JSONL/SQLite worker, before/after on both bases

The repository's `journal_fixture.rs` / `test_storage.rs` stdio entrypoint
ran two deliberately ordinary sessions per source variant (JSONL, SQLite).
For each backend/source: 29 replies across three processes, two exact
journal-filename aliases accepted by the selected backend, ten expected
refusals (non-alias paths, mismatch and audit). Total **232 replies / 24
processes / 16 accepted aliases / 80 expected refusals**. Closed and reopened
the writer, discovered and audited the catalog, retained the two exact records,
and verified the durable sidecar checksum. The actual journal file bytes (full
JSONL or full committed SQLite DB, plus each ordered raw SQLite BLOB) remained
unchanged through the read paths and identical across all four source trees.
The alternate journal was never created. In normalized comparisons only
absolute fixture paths, generated handle/lease IDs, descriptor timestamps and
inventory stamp contents were normalized; raw journal evidence was not.

JSONL normalized trace
`34819329763ed1d213b618193a489c6f0bd4c0f2a5cda559d7f5b553c67c30b3`;
SQLite
`a95786eb18a6a823c9e1171c8e02f74e2f5e7d17df138cec78ca5b176caf17c3`.
File SHA-256 across reopen and all four source trees: JSONL
`12708f35839dccd51aa683226ceb591cc906f88ddacbeff7168461dc9e336d03`,
SQLite
`3974ee86ff0004d48ba8d46fc65d70099e44b600b569838f8909a57f97e63c2f`.

`*-objects.log` certifies `fresh=false` for the actual path crates and the
pinned SDK source; `*-fixture.log` hashes the linked dependency artifacts,
fixture/test source and executable. The production package was compiled for
provenance, not exercised as a stock Conversation, and no claims are made for
GPUI, Portable, OSes other than tested Linux, HTTP, full CI, or wall time/RAM.
No remote writes.
