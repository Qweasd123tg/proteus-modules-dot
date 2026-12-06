# P4 / PR11ap: Cold-open an independently sealed resume base

The existing validated SQLite stage carrier is reused without changing its schema or durability checks. The legacy journal is folded once under the existing source lock using stock Resume semantics. The isolated destination keeps the resulting typed state and checked auxiliary bytes; its receipt binds the original session cutoff, destination identity and sealed content. Opening the staged result does not open or consult the legacy directory.

The positive test compares the entire resume state to the ordinary storage response, checks committed metadata down to the object digest and CAS receipt, then moves the synthetic donor root out of reach before opening the new copy. The state includes canonical IDs and revisions, with the context/usage/turn projections supplied by the same stock fold. This fixture does not exercise nonempty context or usage on its own.

Not a release or a migration marker: this is an isolated resume-and-settings witness, not a proof that all historical audit facts, attachments and writable lifecycle are preserved. It does not replace the existing journal, select a profile, admit writes or switch the normal CLI path. Keep the immutable stage in a separate private directory, not the writable SQLite session slot.

See [native check receipt](checks/native-check.json).

## Reproduce

Entry Modules tree `46251136f9dcdb8eec19b6188f6a38a327cab471`; result `b5e8cdc309024425d85b759a79ae00229ca2813d`. The two physical stage source files are byte-identical to the previously pinned AE version. The test requires a Unix private directory and the coordinated Core lock recorded in the receipt.

```sh
git apply --check /path/to/01-sealed-destination-base.patch
git apply /path/to/01-sealed-destination-base.patch
cargo test --locked -p session-storage --lib service::handoff::base::tests::sealed_base_cold_opens_history_and_settings_without_donor_root -- --exact
```
