# W329 / Storage: release the donor history before sealing the Conversation stage

One independent patch, no Dot prerequisites. Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`; checked Dot `78e5185c1c67a838149428ce92ae83a7bbf1aea8`. Scope is **one-time preparation** of an existing JSONL or SQLite chat for Conversation, not ordinary startup, commit, ACK or history paging.

**Ownership.** The semantic fold, line buffer and encoded-row buffer belonged to the outer prepare function, though all three were last needed in the record stream. Scope them to the stream; after the last source fingerprint check, carry only the validated revision out. The stream returns before the stage manifest, SQLite commit/sync, receiver creation and final receipt. The donor snapshot and slot ownership still enclose the whole preparation. No second scan, new checks, changed limits, schema, journal or wire changes. The staged row count is still checked before creating the receiver.

**Native phase measurement.** Synthetic histories, real session-storage service sources, existing native dependencies, feature private-conversation. Rust allocator live bytes **above a common baseline just before the binding is built**, measured immediately before opening the new writer. Not process PSS and not SQLite's own C allocations.

| Input | JSONL before → after | SQLite before → after |
| --- | ---: | ---: |
| One small message | 20,428 → 64 B | 21,640 → 412 B |
| One ≈1 MiB text | 3,167,072 → 64 B | 3,167,420 → 412 B |
| 24 × 64 messages | 3,335,848 → 64 B | 4,158,124 → 412 B |
| 8 × 1,024 messages | 8,617,432 → 64 B | 12,496,556 → 412 B |

The last case stops carrying roughly 8.2/11.9 MiB of extra Rust heap into writer creation and receipt publication. This is **shorter retention**, not a comparable peak reduction. The complete fold must still exist during validation. Across independent runs with fresh IDs the 8,192-message phase peak was ~8.8 MB JSONL and ~12.8 MB SQLite both ways; for 1,536 JSONL messages the observed peak even varied upward by 68,072 B. No claim of lower total peak, lower idle memory or faster migration.

**Checks.** Eight native migration fixtures per side, all 68 staged records per side compared byte-for-byte to that fixture's canonical committed records, row keys checked; verified stage and receipt, unchanged donor journal, existing-destination refusal, owner publication and idempotent retry. All 80 donor slot probes across five phases × 16 preparations refused a second owner; slot available after return. Also ran the three original preparation/publication test bodies on each side (newer append wins, busy receiver then retry, changed metadata/attachment inventory). Built only the instrumented native fixture using pinned dependencies, not a full workspace, product CLI launch, GUI or HTTP. Applied forward/reverse and rustfmt checked. Local harness: build.py, case.rs, phase.rs, results.log. SHA-256 ready.patch: `24818bf81d0c2a6191af90a9ce691d6c069ce17ff1be60fcdd63b23f9f7329de`.
