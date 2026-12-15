# Desktop: one session-scope subscription boundary

**ARCH188 / proposed #0911.** The new-scope path checked the same runtime lifetime independently for ordinary host events, session updates and the current session source. Those actions now belong to one workspace-lifetime branch. **One product file, +30/−42 lines, −274 UTF-8 source bytes**; two temporary context ID clones previously performed even for settings/preview no longer occur for those lifetimes. The workspace path keeps host events → session updates → source lookup, including independent optional outcomes and setup before a process starts.

Host-owned context selection, host lifetime and Core support, bound-tab event filtering, source session path, manifest admission, cursor advancement after eligibility, tool filtering and projection before serialization are unchanged. A same-context re-addition in the same window still makes no changes; a move updates host/window and clears only the visual revision, and announces only if already running. Subscriptions, snapshots, wire layout, acknowledged preferences and draft state do not change. No app performance or RAM claim.

## Exact application and restore

- Current Desktop `60b0612f74337388fe4d42dd172a5083cd7d6db6`: `533ca65d278b52f9e08f4aeec408af3a7e9cf884 → b62b3914015b016f88caa71f76d9dc279c238ccd`.
- Historical clean `8814d334d39484e34da734d324d1e34ff415cc53`: `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 → facbea90539983071ba150efb7e92f83266b02ad`.
- Dot `a1e9676a18b68ab1388abc22a2e4e5e86f17afe9` through #0909: 107 applicable Desktop entries with known tree checkpoints, exactly replayed and reversed. `548aea3f2e347528e2b07b9249773efbe3475355 → 0855b960f3043e2ce8b867595aa5782d87510240`.
- Same patch, strict exact forward/reverse for all; optional R18 in `src/ui/chats.rs` commutes (`d1d9e31f9bb28518fc67dba749e20c04c2589d64` both). No remote writes.
- SHA-256 `67176e24ef96344a41aeb7d75464533cb249e8c9be3983705f67aece388274ce`.

## Focused source evidence

**5 targeted passes per tree × 6** (plus unchanged ContextUsage unit test on the four trees with that module). **1,152 deterministic traces per tree** with identical SHA-256 `e78678c8441506fc4155421595df62c6b51792506d1b61151dff309a5a9e9f60`. Compiled actual `ensure_scope`, Host subscription filters/wrappers, lifetime check, cursor, manifest admission and session projection, with authentic `SessionChanged` and serialized `Outgoing::SessionUpdate` fields and real SDK/Core DTOs (warm `ef797c48`, matched unchanged relevant declarations at `438d6922`). Matrix includes all three runtime/host lifetimes, weak workspace expiry, Core support, bound tab updates, partial setup, pending process, stable/moved window, exact session path, repeated/late events and per-tool payload filtering. Eight compilable local state/ordering variations fail assertions or differ from the trace hash.

Headless weak workspace/GPUI subscriptions and source resolver use typed doubles, as do process presence and announcement capture. No native GPUI window, extension process, real socket/wire channel or service execution. `bash run.sh SOURCE [SOURCE...]` is configurable with `PROTEUS_RUST_ENV` and `PROTEUS_TEST_RLIB_ROOT`. `bash mutate.sh PATCHED_SOURCE` confines the state/order probes to disposable local fixtures.
