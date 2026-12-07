# P4 / PR11ao: Inventory what the journal does not cover

The verified source guard retains the exact immutable source identity, writer generation, final logical revision, and journal fingerprint. While holding that same guard, the converter can capture a bounded inventory of auxiliary inputs (relative file, byte length and SHA-256) rather than treating a matching journal digest as an entire migrated chat. The inventory reads source data; it does not persist a marker, expose a public route, or authorize activation.

The new test writes a normal metadata document and its CAS receipt next to a genuine committed text journal, then confirms the fenced inventory includes the identity and metadata files, skips a known regenerable cache, and that stock readback still returns the exact metadata. It runs on synthetic JSONL and SQLite. This is not a proof that the current receiver carries those inputs.

See [what still prevents activation](completeness.md) and [the native receipt](checks/native-check.json).

## Reproduce

Apply the patch on the exact PR11an Modules tree, then run the same coordinated Core dependencies as the parent check:

```sh
git apply --check /path/to/01-identify-receiver-inputs.patch
git apply /path/to/01-identify-receiver-inputs.patch
cargo test --locked -p session-storage --lib service::handoff::tests::fenced_inventory_keeps_metadata_outside_the_journal -- --exact
```

The receipt lists the three unchanged fence, reopen, and writer-release controls in addition to the new inventory case.

The inventory is a relative-file content check, not a full filesystem snapshot. It retains observations of SQLite companion files conservatively, without implying their physical bytes are the logical data to migrate. It excludes only the verified journal and exact stock cache names.
