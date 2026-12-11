# Normal context preparation: reuse source identity indexes for unchanged history

**Source**: Proteus Core `1f2dd17e279212ecd23acd61732758c390b496b8`, `crates/proteus-contracts/src/contracts/compaction_validation.rs`. The Models/Modules producer was inspected at `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`. One production condition and one regression test. Exact clean and reverse apply verified.

The ordinary workflow calls this validator after context preparation; the Core host also calls it after the hook chain. Previously even a successful unchanged result allocated four history-wide indexes. The validator already checks exact element equality and forbids replacements on unchanged history. It also already builds indexes for unique input message and part identities. When the source message count and total source part count implied by those index sizes equal the corresponding output counts, both ID spaces are unique; hence each unchanged output record is exactly its source record. The two output indexes and redundant record comparisons are then unnecessary.

No rule or public API changes. Empty/nonempty inputs, changed history and user mappings retain their old checks. On a duplicate ID the **same existing verifier** handles the whole case, including first-message vs last-part precedence. The new regression test exercises equal unchanged histories in which two parts reuse an ID with different payloads: the existing first error must report changed content under an existing part ID, not the later duplicate.

**Extra live heap requested solely during `validate_context_preparation_output`**, excluding caller-owned prepared messages. Synthetic inputs, 3 repetitions for each source and variant:

| Messages × parts | Case | Before | After |
|---|---|---:|---:|
| 0 × 0 | unchanged | 0 B | 0 B |
| 32 × 1 | unchanged | 5,440 B | 3,232 B |
| 1,024 × 1 | unchanged | 172,096 B | 102,432 B |
| 5,000 × 1 | unchanged | 688,192 B | 409,632 B |
| 50,000 × 1 | unchanged | 5,505,088 B | 3,276,832 B |
| 5,000 × 12 | unchanged | 6,963,280 B | 5,120,048 B |
| 50,000 × 1 | changed | 5,505,088 B | 5,505,088 B |
| 50,000 × 1 | unchanged, conflicting message identity | 5,505,160 B | 5,505,160 B |

At 50k × 1 that's ~2.13 MiB less transient heap for this function while preparing a model request. Multiple validator invocations are not additive process-PSS savings. This is **not** a measure of first open, steady-state, a complete turn, or the installed Desktop.

**Verification**: compiled the pinned, patched `proteus-contracts` crate locally with cached native dependencies; 70/70 tests under `contracts::` passed, including the 9 preparation/diagnostic tests, 3 identity validation tests and ordered hook propagation. A separate native A/B fixture compiled the exact validator source and compared against the original: 6,147 inputs on each version (92 accepted, 6,055 rejected, 9 exact failure texts), each additionally checked using a borrowed material-list iterator. Cases include empty, modified and reordered messages; duplicate message IDs; same and divergent canonical parts under a shared ID both within and across messages; differing roles, provenance/scope, invalid replacements and chained error conditions. 144 dedicated memory trials; no actual provider, tools, workspace build, external requests or accounts. Measurements in `receipts.json`.
