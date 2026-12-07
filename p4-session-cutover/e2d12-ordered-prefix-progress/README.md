# P4 / E2d12: Commit to ordered accepted history, not just its last turn

The incremental digest binds the selected storage birth and each
validated opening and terminal receipt in order. Histories with the
same last terminal but different earlier terminals no longer have
the same prefix proof. The digest covers terminal receipts and
opening ownership/metadata, not the entire individual fact bodies.
It is not a permission, signature, or replacement for reading and
verifying the actual physical rows.

A private V3 owner record can represent the immutable first anchor,
one confirmed exact head with its digest, and at most one exact
pending successor. The codec enforces shape and dense visible
append boundaries; it does not treat a pending receipt as a commit.
Ordinary ownership, the V1 reader and the V2 reader do not adopt
this record. This package does not add a V3 publisher, automatic
upgrade/recovery or a product reader.

Apply 0001–0003 on the E2d11 Modules production tree
`7106b5b7d8e6118ddaa6f94ef28756a7276b55b8` to produce
`cc8a0cc3807caf7485aae2f49d1aa6f5964c4f33`. Optional 0004
includes the preceding fixture overlays and yields
`3763d3c5b72dfa20276b6b558dacb4c29c17e026`.

Built the exact non-test library and both exact test binaries.
Four focused tests passed: a prefix digest test, the existing
first-append regression, and two native JSONL/SQLite migration
fixtures. Each native fixture wrote two real terminal records,
recomputed the digest when rereading their receipts, and round-tripped
the confirmed and pending V3 shapes in a detached copy of the
ledger. The actual V2 ownership record was not changed. No runtime
throughput gain, installed Desktop change or writable migration
rollout is claimed.
