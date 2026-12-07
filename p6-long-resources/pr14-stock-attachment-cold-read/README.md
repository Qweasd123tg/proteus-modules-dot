# PR-14: a committed attachment can be read cold, with a byte limit

The ordinary session owns the blob. The test writes a small synthetic PNG
under the existing writer lease and commits its canonical image reference.
It releases the writer, discards the store object, opens a fresh service,
recovers the reference from a snapshot, then releases the snapshot before
reading the blob. Exactly the recorded byte limit works; one byte less is
rejected. It does not read the provider-facing path or reacquire a writer.

The native targeted test passed for JSONL and SQLite in one test filter.
Exact Modules source, Core dependency pin and artifact SHA are in inputs.json.
Equivalent named target on the pinned checkout:
`cargo test -p session-storage --lib tests::metadata::stock_readback_resolves_a_committed_blob_ref_after_the_writer_is_gone -- --exact`.

Test-only, no new wire/rights. Fresh service address object, not a fresh OS
process. A reference does not keep an attachment after the owning session is
deleted. This is not an independent artifact owner, general GC or detached
execution storage.
