# Desktop: one owner for saved window layout

**ARCH185 / proposed #0893.** The paths that persist a changed window and that release a window both used to assemble a layout/owner pair and write it to client preferences themselves. Both now call one private `WindowGroup::save_layout`. Same ordered window merge and omission of unsent draft chats; the live layouts are not filtered. **One product file, +20/−21 lines, −180 source bytes.** This is an ownership cut, not a claim of faster startup, lower PSS, or fewer writes.

A normal persist still saves the aggregate even if the window ID is no longer in the group. During release, removing the window and closing the phone and backend lease for the last window still occur before the quit guard; quit itself still suppresses saving only on the release path. No owner or empty window group still causes no preference write, so the last known layout is not overwritten on close. The temporary new read borrow is synchronous and drops before the `prefs::update` callback, just as the old mutable borrow did. The two preference fields are still changed together in the same update. No layout primitives, widget/focus code, Core API, authority, ACK, drafts, or serialized preferences format changed.

## Patch, historical stack, restore

- Current Desktop `60b0612f74337388fe4d42dd172a5083cd7d6db6`: `533ca65d278b52f9e08f4aeec408af3a7e9cf884 → cb06f7d180878b1fd42e2539449179fc6f86d77f`.
- Stock archive `8814d334d39484e34da734d324d1e34ff415cc53`: `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 → 991f529a8178d41913d765a290d65951277a6e93`.
- Dot `a979385cedbaffe0f17835fd651074fae29b9a78` through #0891, all 101 exact historical Desktop applications verified/reversed: `0c792a5bcbe31f38a1c05f64f238f1326efa9d13 → d45e898476923716fcdb473a4f888d87ee2fb78e`.
- Single patch; strict forward/reverse with exact rollback in each case. Optional R18 (`src/ui/chats.rs`) commutes: both branches finish at `88d572a6202e7d4669aba0c24ce38af5144fa9bf`. No remote changes.
- SHA-256 `61e8615f0156abfa0df74b2c47dcde1a12869df5edc39313a8c1f1a948f21081`.

## Evidence

**5 headless source tests per tree on all six before/after trees.** Actual `persist`, `release`, `saved_layout` and the new shared writer (candidate), actual `TabWorkspace` DTO and the corresponding unmodified native `proteus-tabs` crate from each source tree. **2,160 deterministic scenarios per tree** with identical SHA-256 `0ec16dac16c461cfb72d1f850e7d2d32f5997d7ef09c99a50ca15de36d69b996`, including detached/same-root windows, layout/owner pairing, drafts, no current Core, missing IDs, final-window release, quit order and no-op preference publications. Each preference callback in the fixture checks that the group borrow has already ended. Eight focused behavior mutations compiled and were detected. Native headless `proteus-tabs` suite: **86/86 each for current, clean historical and stacked historical sources**; the patch does not touch the crate.

The fixture uses typed doubles for App/preferences callback, window handles, phone and Core lease, assertions for exact serialization and modeled callback ordering. No GPUI process, production preferences writer, real socket/process shutdown or display test. Tests/runners are standalone evidence; pass one or more Desktop source trees to `bash run.sh SOURCE...`. Set `PROTEUS_RUST_ENV` and `PROTEUS_TEST_RLIB_ROOT` to matching Rust and warmed dependency directories. `bash mutate.sh PATCHED_SOURCE` confines negative variations to disposable fixture files.
