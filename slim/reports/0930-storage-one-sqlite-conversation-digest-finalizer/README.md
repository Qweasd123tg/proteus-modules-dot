# ARCH191 Storage #0930 — one SQLite Conversation row-digest suffix

The terminal and canonical carrier encoded big-endian coordinates and appended
the unchanged raw body in two separate SHA-256 paths. One private
`finish_row_digest` now owns exactly the ordered `u64` words, raw body and
finalization. Each existing path still initializes its own tagged binding:
terminal `[ordinal, previous_revision, current_revision]`; canonical
`[base_sequence, absolute_sequence, previous_revision, current_revision]`;
nested owned open/fact material
`[previous_sequence, previous_revision, fact_ordinal]` followed by the same
separate `ConversationOwned/v1` digest. These are **not** interchangeable
formats or receipts. No domain check, key, byte bound, history revision
validation, owner lock, durable write or SQL transaction was moved or removed.
Product +20/-23 (net -3), no repository test additions. No performance claim.

## Exact source and reversal

`current.patch` SHA-256
`777132fa63bd4eb9ada0188ef9f554cf61b06cc0b2f948ccec27c931ec4130c4`
is the single patch for current and archive. Generated diff offsets and blob
IDs differ; the hunk context and edit match exactly.

- Modules `ab511712b807cbcaf02b171f2c88e7f1fa099ab3`: tree
  `11d6db9db6fc6f40210194acf25e5764391cb2c5` →
  `148104b390b58a7e51b1d9c02b5ea8d1ba664d40` → original.
- Archive: Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` + 82
  byte-verified ready/context patches through #0924, Dot
  `1ca2a75b7f61c867be0c197d6b3d89e74da2323f`: tree
  `5efbcb13780bc8e7228da62cd7b8939c395bc776` →
  `9bbdc36a4be4b839afaceff33855bbcfece65c6c` → original.
- Second application fails without changing the index. Reversing the entire
  archived series returns stock `ad0bb0adfe25818db4d2ce3a698869889de3d700`;
  independently hashed physical trees agree.
- Actual Modules Cargo.lock uses SDK from Core
  `4ea55a2ad91b7cdcf9e20d94cf11119c14cf5803`, not contextual Core main
  `438d692256c7ba7816752ce707d71127a6ceed73`.

## Verification

- 7 native RecordStore tests on each exact tree (**28/28**): terminal retry,
  owned attempt/fact recovery, invalid revisions leave head unchanged, exclusive
  slot, exact quiescent tip, canonical genesis, pinned canonical snapshots,
  bounded record, distinct revision vs row sequence and cold retries. The
  session-storage package is compiled in the same graph; zero selected tests
  there are not counted. The initial single-package 7-test run is not counted
  twice. It built an alternate feature graph; the verified 61,808 KiB of
  lane-owned, newly generated artifacts were retired before proceeding.
- Stock Conversation stdio runs both a short history and a larger than
  64 KiB predecessor through ordinary commits, target reads, old snapshots,
  restart, retry and handle expiry. Independent Python hashlib validates
  every complete persisted BLOB digest against the actual row/header/binding.
- A separate native probe links the same freshly built RecordStore artifact.
  It constructs fixed terminal and canonical bindings with nonzero canonical
  base 61,000 and base history revision 4; one advance and one unchanged-history
  operation, plus genuine owned opens and facts. The native API reads both
  accepted receipts and bodies back after connection close. Independent
  SQLite read-only enumeration plus SHA-256 verifies the exact byte framing
  and both digest layers for each owned open/fact. No malformed/exploit payload
  is generated here.
- Per variant Cargo source/matching artifacts, including changed RecordStore
  and production SessionStorage, have `fresh=false` in `*-objects.log`.
  `*-probe-objects.log` proves the exact RecordStore link artifact by checksum.
  No GPUI, Portable, full CI, elapsed-time or RAM claim. No remote writes.

All four source variants matched: **248** stock stdio replies across
16 worker processes, eight expected expired-handle refusals and 24 persisted
stock row digests independently reconstructed after restart. Normalization
removes random handle/path identifiers; the raw on-disk digest check separately
uses those real identifiers. Fixed-binding direct probes compare full raw
payload hashes and recorded receipts for **32** persisted records total,
including the nested owned rows. Report SHA-256 for each identical direct
probe: `3f2e2b7bcd482cd984103e1cff2696b5d0580c6f998d900f3510e3acd3907c7a`.
