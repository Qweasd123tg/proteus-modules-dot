# P4 / E2d4: Retain the exact first-terminal expectation before commit

The existing stock Control ledger gains a strict versioned owner with
the immutable V1 owner pins and one expected first-terminal receipt.
The expectation is not evidence that SQLite has committed. The narrow
pre-Finish hook gets the exact physical digest, literal-body hash, owner
and boundaries from the already selected writer, without computing the
physical digest twice. It can atomically persist the expectation only
under the matching opaque stock guard and selected receiver binding.
The caller holds stock before receiver; the hook does not acquire
either lock. Ordinary Finish does not opt in, and a V2 marker is not
interpreted as the ordinary owner by an older reader.

On synthetic JSONL and SQLite stock sources the native fixture ran the
actual offline coordinator and opted in for one real RecordStore Finish.
It read the durable expected receipt while the receiving terminal was
still absent; after the normal commit and writer shutdown, two exact
reads matched that terminal to the independent stored receipt. A
separate exact older stock executable explicitly rejected the V2 donor
but opened the unchanged ordinary sibling in both cases. Its reads did
not change bytes or file identities. Targeted one-way CAS and existing
V1 owner controls also passed.

Production Modules patch 0001 applies to
`d16b77dbec14276a249ef1a7861d91f3e8ed3e40` and builds without tests
(tree `af50d936f5c5b13b2e76bfc95dc2ebf061fe1014`). Native witness 0002
then gives `7baf0c072f3ebcfd58974092b9ca55c9fda82988`. Use the Unix
private-owner-resolution configuration and exact pinned binaries in
the native receipt. check.py drives only disposable owned fixtures.

This is the internal ordering and compatibility proof, not a new
ordinary launch route, an automatic recovery guarantee, an installed
Desktop run, or canonical chat reconstruction. The synthetic terminal
body exercises the physical RecordStore boundary. The trusted
continuation assembler and the startup that consumes its persisted
expectation are not yet connected to normal execution.
