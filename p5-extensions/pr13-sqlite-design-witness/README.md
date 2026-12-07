# P5 / PR13: persisted schema generation witness

Design-only Python fixture for a private display-preference namespace. No
Proteus sources, SDK, permissions, wire, storage module, or public API changed.
Run with `python3 -B sqlite_namespace_witness.py` (Python 3.10+, SQLite 3.37+
for strict tables). Only Python's standard library is used. The local database
is created in a disposable directory next to the script.

One SQLite row per namespace contains its version, generation, revision and
value. The lookup uses the full namespace tuple plus schema version and
generation in the same statement returning the revision and preference. A
second seeded namespace shares the schema and owner name but has a distinct
workspace. Its value must not change during the proof. For all four updates,
a writer process makes a real commit and exits before a distinct process
opens the database read-only. The controller keeps prior issued handles, not
expected result overrides.

| Commit | Schema version | Generation | Revision | Result after reopening |
| --- | ---: | ---: | ---: | --- |
| Seed | 1 | 4 | 20 | Original handle can read |
| Ordinary edit | 1 | 4 | 21 | The original handle still reads the new value |
| Migration | 2 | 5 | 22 | The original handle is denied, a new V2 binding reads |
| Recreated schema label | 1 | 6 | 23 | Both earlier handles are denied, a fresh V1 binding reads |

The final row is an ABA control for generation, not a recommendation to allow
schema downgrades. Omitting the generation filter in a negative-control copy
still passes the V1-to-V2 check but fails when V1 is seen again.

This follows the existing worker receipt proof's pattern of commit, worker
exit, and new reader, but uses its own SQL table and a synthetic application
binding. Stock Modules stores metadata through `storage/session-storage/src/metadata.rs`
(`compare_exchange` lines 202–243 on the inspected snapshot), with atomic
replacement of one envelope; its writer lease generation is not a schema
generation. The witness is not a claim about existing JSONL/SQLite storage
compatibility, verified host authorization, production migration, operation
receipts, concurrent CAS, crash recovery, or quotas.
