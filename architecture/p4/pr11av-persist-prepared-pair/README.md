# P4 / PR11av: Retain prepared verification across processes

The prior prepared pair held the independently expected origin and seals only in memory. The private preparation path now stores the exact origin and both role-specific seals in a bounded write-once receipt. Receipt issuance is bound to the already held stock source lock. The cold reader must independently receive the expected receipt digest; it cannot use a digest read back from the same destination as authority.

The reader verifies the two SQLite artifacts and reconstructs the typed resume and ordered records, with no access to the donor. The verification receipt does not activate either artifact, take a writer, choose a profile, or replace the original session's ledger. A half-written or unverified prepared destination is never a selected session.

The native proof launches the producer and reader as separate OS processes using synthetic stock storage. See [native checks](checks/native-check.json).

Entry Modules tree `ff77a778ef20a76d1204639763d402681c6b96c1`; verified result `fa2b33a49583f39fe4985626d738a46bd790a266`. In each of the JSONL and SQLite cases the real producer runs first, returns an externally retained digest, and exits. The cold reader uses a separate process and an independently captured stock oracle, verifying all six original journal records, typed resume and stored settings/receipt after the synthetic donor is removed. The three destination files remained byte-identical during the read.

Reproduce with the existing coordinated Core dependency lock. Build `cargo test --locked -p session-storage --lib --no-run`; use the exact native libtest names listed in the receipt with `--ignored --exact --nocapture`. Pass `PROTEUS_AV_DEST` as a fresh canonical 0700 destination and `PROTEUS_AV_ORACLE` as a new file in a separate private control directory. The producer takes `PROTEUS_AV_BACKEND=jsonl|sqlite` and emits `AV_PREPARED_SHA256`. Supply that independently retained value as `PROTEUS_AV_SHA256` to the reader, not a new digest read from the prepared directory.
