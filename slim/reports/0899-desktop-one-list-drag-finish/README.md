# Desktop: one owner for finishing a list drag

**ARCH186 / proposed #0899.** Three paths manually reset the same active row ID, captured hold and hover flag. They now use private `State::take_active_drag`. The two render recovery paths discard the previous ID; mouse-up moves it into the existing owned callback path rather than cloning it before the event owner is known. **One product file, +12/−14 lines, −103 source bytes.**

Press/arming and active drag remain distinct. The existing render guards (native drag absent, captured rows/revision changed) keep their prior timing, including canceling only the matching native drag. On a captured left mouse-up, removal still wins over reorder, the release position drives insertion, a no-change order does not start a fresh pending reorder, and a foreign drag does not receive the local row ID or get stopped. Press timer cancellation, read of the old armed flag, scoped pending order, native-stop → callback → propagation stop, foreign armed refresh and preserved insertion anchor are unchanged. The other mouse buttons/phases, Escape path, focus handlers, accessibility, and public widget contracts are not edited. No timing, new allocation, or whole-app RAM claim; the scoped fixture observes one fewer clone of the active ID handle in each tested mouse-up route.

## Exact apply / rollback

- Current Desktop `60b0612f74337388fe4d42dd172a5083cd7d6db6`: `533ca65d278b52f9e08f4aeec408af3a7e9cf884 → fb5165d66e9f6b731bbaa1859568c2aa2104709c`.
- Clean historical `8814d334d39484e34da734d324d1e34ff415cc53`: `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 → 68460011c24b726e9f445885bfad7a3a93d5a956`.
- Dot `3d8997f0be944eb2affd56766ac92cb550b2bca2` through #0897, all 103 applicable Desktop entries checked/reversed (published #0897 archive-qualified variant): `7ab0c23e363b5b0b245dbe22ede260d9932274e8 → 16841caa96945f3ff65627d4c0ac50a3265da329`.
- Same patch forwards/reverses all three exactly; optional R18 in `src/ui/chats.rs` commutes (`6fc01598b367c65236530855b5efcaa448059c93` both). No remote writes.
- Patch SHA-256 `4279025ae5467410538bfbcef97f31ffcec61b554df4e38ba42d120e181bd678`.

## Focused headless evidence

**11 passed per tree × 6** (including 7 existing hold tests). Exact excerpts of `State`, drag preparation, mouse-up capture registration/handler, pending residency, and geometry's preview order, compiled with typed window/state/geometry doubles and a shared-string clone counter. **10,368 ordered behavior traces per tree**, identical SHA-256 `645fa7ea1ee4aa378be68690ad76316c5ef6cdddf48a4710e5054787d13dcb9b`. Matrix varies owner identity, missing/current active row, stale or absent hold, phase/button, mouse position, removal targets and concurrent authoritative order/epoch replacement. **9 compiling negative variants detected**; the test of extra ID clones is intentionally independent of the unchanged presentation digest. The three clone probes (own reorder, own removal, foreign mouse-up) changed **2→1**, **1→0**, **1→0**; the order-building clone itself remains where necessary.

No native GPUI window, hardware pointer, focus rendering, Desktop performance run or OS drag. Existing native visual tests unchanged and not run. To reproduce with Rust 1.100.1 and warmed dependencies, pass checkout(s) to `bash run.sh SOURCE...`, set `PROTEUS_RUST_ENV` and `PROTEUS_TEST_RLIB_ROOT` when outside the original harness environment, and run `bash mutate.sh PATCHED_SOURCE` for disposable local negative variants only.
