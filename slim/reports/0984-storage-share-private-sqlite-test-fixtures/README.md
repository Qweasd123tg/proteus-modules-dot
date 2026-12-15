# Storage: share the existing SQLite test fixture setup (#0984)

SQLite Conversation and SQLite Stage tests independently built a fresh 0700 temporary directory. Use one test-only helper. Seven Stage tests share the same temp-root/records.sqlite path setup and three reuse the identical borrowed synthetic row. Root lifetimes, the two distinct test fixtures' records, assertion inputs, asserted errors, callback order, and mutations remain unchanged. No test removed or weakened. Product code, serialized bytes, and product permissions are unchanged; Rust test code +47/−60, net −13 lines, including the now-unneeded extra import.

## Apply and reverse

The same `current.patch` applies once to either input, and cleanly reverses:

- Current Modules `22c3e08835d834ea2f7899c3148742c85d2ef693`: `d2163abaecdc406241c59907b3ef2ddb6b9492d2` → `0884778a712787dcaaca45f650faa9b940aa1dcd` → exact input.
- Archived Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` after 90 selected Storage/context patches through #0978: `0e505f9398e1c98c5f074ea04b7e812364b8e797` → `beb176a4f2635ee10b0c16413adc9c9313881443` → exact prior stack. All 90 patch objects were matched against Dot `59790d8938770ee9795ce37d836d544cb94de488`. The preceding set also reverses to stock `ad0bb0adfe25818db4d2ce3a698869889de3d700`. Do not apply the archived stack to current main.

Git-index verification rejected a second application without changing either tree. Patch SHA-256 `c49b9834815a9784fb6943c985e1a2b263b6dc82ad295bc7962ea2d6f32bc079`.

## Evidence

- All **25 RecordStore native unit tests** passed on all four exact source trees (100 passes, 0 ignored/filtered), with identical discovered test names. This includes all eight Stage tests and the 12 Conversation tests. Independently inlined the fixture calls and compared the resulting bodies against the baseline for these 20 tests on both bases, including the literal row and directory mode. All other product files/fixtures match their original bytes; the public crate source matches point-for-point after removing the new explicitly test-gated helper.
- Rust 1.100.1 emitted metadata separately for default, sealed-only, SQLite+object, SQLite-only and object-only, across all four trees (20 emissions). Both final patched trees were rebuilt with warnings denied (clean stderr). Before native tests each of the 15 files matched its Git blob. The reduced registry lock retains 92 exact dependencies from both actual Modules locks; the cached libraries were built with workspace features (a superset), including the matching SQLite bundle and allocator-api2 provenance. Exact local RecordStore doesn't depend on Core. No full worker/Core/GUI or non-Linux runtime claim.
