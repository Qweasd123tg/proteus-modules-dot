# P4 / PR11at: Preserve the original ordered action journal

The sealed resume copy includes the state needed to show or continue a conversation, but that projection alone does not preserve every historical action. The opt-in fenced converter now retains each accepted original typed record in source order during the existing validated journal pass. The bounded capture belongs to the same accumulator as the stock fold, so a discarded replay attempt cannot leak rows into a successful archive. Ordinary storage and resume-only staging are unchanged.

A companion SQLite artifact uses the existing immutable stage carrier and an independent expected seal. It is separate from both the existing resume-base file and the writable SQLite slot; it cannot activate a migration or grant a writer. It preserves the original record identities, revision coordinates, times, attribution and typed payloads. Synthetic physical row ordinals inside the seal are not replacement record IDs.

The positive native test compares the verified companion against ordinary storage's ordered journal read, after the synthetic donor has been moved away. It checks all six complete records, including the recorded call, decision, effect and result without invoking a tool. The companion and existing resume base are generated under the same source guard and both reopen without the donor. This is semantic journal preservation, not equality of the source's physical JSONL/SQLite bytes, and not a claim that the normal app's audit reader is already connected.

See [native checks](checks/native-check.json).

Apply after AS Modules tree `a319a2cfabc0eb27694f2bfd1ba82f1d5fcf98af`; result `d6988bf4c28f06a8ecf6933ad9cd7adff2cdda79`. Use the existing coordinated Core dependencies pinned in the receipt. The new case runs on both JSONL and SQLite, and the same four AS checks are retained.

```sh
git apply --check /path/to/01-seal-ordered-audit.patch
git apply /path/to/01-seal-ordered-audit.patch
cargo test --locked -p session-storage --lib service::handoff::audit::tests::cold_audit_preserves_each_stock_tool_lifecycle_record_without_donor -- --exact
```
