# ARCH192 Storage #0936 — one optional-file interpretation for two ledgers

The metadata envelope, a legacy metadata file, and the Control ledger used
two handwritten variants of the same physical-read rule. The single private
`optional_file` adapter now interprets only an `std::io::ErrorKind::NotFound`
from the original bounded read as `None`. It moves the already read bytes
unchanged, or returns the same original error (no conversion of parser errors,
limits, directories or other I/O errors to absence).

The two ledgers are not unified: Control still checks explicitly for missing
ownership before accepting `None`, and validates the published owner after
a successful decode. Metadata still distinguishes absent ledger, absent key,
old JSON fallback and tombstone; it still hashes and decodes old data in the
prior order. Existing read-size hints, byte limits, locator validation,
durable writes, lock, incarnation, and receipts are unchanged. Product
+37/-44 (net -7). No schema, public setting, or performance change. The
separate uncompiled private transport simplification is not in this patch.

## Exact base and reversal

Use one `current.patch` (SHA-256
`340eec17a06d082d4cde9fc9ce2b2ce672e3b6db196b55b2faaec1490c6cda5f`)
on current or on the historical archive. The generated diff contexts are
identical modulo blob IDs and line offsets.

- Current Modules `ab511712b807cbcaf02b171f2c88e7f1fa099ab3`:
  `11d6db9db6fc6f40210194acf25e5764391cb2c5` →
  `0973aff4104d59890262d0867a6129626fe62978` → original.
- Archive Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` plus 83
  byte-matched Storage ready/context patch files through #0930 at Dot
  `541a97c970bb9230f2afdb3627871a924d88853d`:
  `9bbdc36a4be4b839afaceff33855bbcfece65c6c` →
  `3990bad499e656920c1978a2ba8f852be9afd01a` → original.
- Second apply refused without index mutation. Reverse all archive patches
  back to `ad0bb0adfe25818db4d2ce3a698869889de3d700`. Independently hashed
  materialized source trees agree with both index proofs.
- Actual lockfile pins Core SDK
  `4ea55a2ad91b7cdcf9e20d94cf11119c14cf5803` instead of the contextual
  Core main `438d692256c7ba7816752ce707d71127a6ceed73`.

## Native and running worker evidence

Eight native session-storage tests per exact tree (**32/32**): ordinary
unmaterialized Control read versus first writer generation, stale retired
locator versus fresh incarnation, metadata-only empty sessions, CAS receipt
reopen and conflicts, previous ETag fingerprint, legacy JSON import and
tombstone, metadata-only ownership without replay, and existing ledger
receipt validation.

The compiled stock Conversation stdio worker runs two ordinary local
fixtures per tree, including non-ASCII metadata. It checks initially absent
metadata, selected legacy JSON read, unchanged raw legacy file after a durable
tombstone, same-operation-ID idempotence with verified bytes, an upload kept by its
receipt, and cold restart. It separately demonstrates that a generated test
fixture with its sibling Control missing is refused without writing, and
that a directory in place of an optional document still gives the original
non-regular-file error. The harness temporarily moves and restores only its
own disposable fixture ledger. Canonical records, receipts, and the recorded
ledger/object raw hashes remain as before.

Cargo compiler outputs certify the exact fresh `record-store`,
`session-storage`, and shipping binary sources; `*-objects.log` records them
and the pinned SDK along with their actual artifact hashes. No full CI,
GPUI, Portable or timing/RAM claim. No remote writes.

Exact normalized reply traces and raw ledger/object SHA values agree on all
four source trees: **288** replies across 32 actual worker processes, 40
expected refusals. Case-0 SHA-256
`cd8749aeb9693b9ad2dcfbbc487545d30a9af22e411531ba2a94b82e63a7ea88`;
case-2
`8e17da8b13886edefe3911b4cd7cfe2656ab9690751d01b5638a47064bdcc0d3`.
