# ARCH194 / #0948 — one exclusive SQLite file reservation

## What changed

The independent SQLite staging file and a fresh SQLite Conversation file used two local spellings of the same reservation: write-only, exclusive create, Unix mode 0600. Both now call one private RecordStore physical helper. Each caller still owns path/parent checks, lease, context, database open, WAL/DELETE policy, transaction and durability sequence. In particular the stage annotates errors with `reserve new SQLite stage`, whereas Conversation keeps its existing raw errors. Absolute paths, public contracts, file modes, record/digest encodings and permissions are unchanged. **+15/−18 product**; no tests edited or removed.

## Source

- Current Modules `458f6676df60cb37ca96cb73087d5f68fe77c7db`: `dcdbeba2ec3362cc1d4a130d8a35e7b8c01bf634 → 2926e705942186f75bb36684c4d4b67c98617721 → dcdbeba2ec3362cc1d4a130d8a35e7b8c01bf634`.
- Historical Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` plus the 85 exact Storage patches through #0942 at Dot `cc36bacf43c6696d8f83e63dd7bf72949b1bf661`: `ffbf61e0c8fffbe428b7f5d24af3ca39bfc8dd65 → 37f291840ffb27b6f2b689ffc022774258a32179 → ffbf61e0c8fffbe428b7f5d24af3ca39bfc8dd65`. Historical alternate filenames as recorded in the published sequence, with #0824 excluded.
- Same **current.patch** either side; SHA256 `718b4e926ae0deb1f2654556e88ba52618a39bb615e8a9cc795ebe92d823eae6`. Repeated forward apply is refused non-mutating, archive reverses to its stock Modules tree. Verified exact Git application and independent physical source-tree hashes.

## Native scope

Full current Modules Cargo dependency resolution was attempted with `--offline --locked`, and refused checkout of `Proteus-core@83040d80a2ed41ba2eca5ea80f5acbc2e08fc9d5`. This is the locked Core dependency, not the current observed Core main `8228ee1cfdbc733af0ed0afd9180aa4400d1eaf1` and not the older local Cargo Core dependency. No substitute or remote download was used.

RecordStore itself has no Core/SDK dependency. Verified byte-identical standalone crate copies for all four trees. Its isolated `cargo metadata --offline --locked --all-features` reduces to registry entries whose name/version/source/checksum are all included in both outer locks; the 92 registry entries were pruned **from** the outer lock, not updated to latest releases. Exact local source is linked with the same verified registry library files and their checked versions (using warm Modules feature supersets), not an older RecordStore binary or worker. These are direct native tests of the affected crate; no claim of full Modules/worker, HTTP, GUI, Portable, memory or speed.

**40/40 existing native unit tests** (10 on each current/historical before/after tree). Four separately built RecordStore libraries also served **8 direct probe processes**: one per side at each umask 000 and 077. Both file types retained mode 0600. Stage refuses existing regular names and an existing local link while preserving the underlying EEXIST and stage-specific context; neither file is replaced. The Conversation create entry point still refuses an already reserved slot with ordinary EEXIST. Both paths preserved checked cold readback, persisted bodies, revisions, stage seal and Conversation receipt in every run. The direct probe output is byte-identical across all eight runs.

The warm feature superset includes hashbrown's allocator-api2 0.2.21; it was verified from both original workspace locks at the same exact checksum. We did not silently substitute the separately resolved minimal dependency configuration.
