# P4 / E2d11: Reopen a migrated history with two independently pinned commits

Read a bounded dense prefix in one read transaction instead of launching
a verifier for every terminal. Reuse the canonical append parser for
each record, verify the actual associated admission and preserve the
sealed prefix. The first expected receipt comes from the existing V2
owner, and the test-only second receipt is independently retained
from the actual committed writer. No observed latest head is used as
a substitute for an expected receipt.

The exact non-test library and native test binary were built. A
disposable JSONL source and a disposable SQLite source were each
converted and advanced with two different physical RecordStore
appends. Two separate opens per backend reconstructed the same
ordered messages, UUID, revision and last turn. The first-only
reader refused the advanced head, as intended. A small prior
first-append regression and a three-record projection unit also passed.

Apply 0001–0003 to the E2d8 Modules production tree
`68254b529a662aef041c2af7834d2086a13446e5` for
`7106b5b7d8e6118ddaa6f94ef28756a7276b55b8`. Optional 0004 includes
the preceding fixture overlays; the resulting native fixture tree is
`33edc08b3ba32e6d62313f05d3bc57f14dd63587`.

The physical reader checks internal density and matched opens. First
and last receipts do not independently attest intermediate contents;
the fixture bridge only admits two adjacent independently pinned
records. A durable general-prefix acceptance scheme is a separate
requirement. No ordinary runtime, worker wire, installed Desktop,
or writable migrated continuation is enabled by this package.
