# Desktop: retained widgets hold the weak view, not a boxed dispatcher

**ARCH190 / proposed #0923.** All five production constructors of a retained widget action captured precisely the same weak view inside a separately allocated `Box<dyn Fn>`. The action now stores that weak view directly and uses the existing `DeclarativeView::act`. Deleted its one-use factory adapter. **Production path −7 lines / −183 UTF-8 source bytes, one less boxed allocation at construction.** The existing widget test sink is now explicitly `cfg(test)`, accounting for 19 test-only lines; the complete patch is **+32/−20 lines** including those tests. No public constructor or protocol is exposed.

Rebinding still changes only the current action name; the recipient remains the originally retained view. A released view is still ignored (no clone of the action name is needed on that path now). No retargeting by ID or new weak upgrade behavior. Row JSON and explicit JSON null remain payloads; queue failure still leaves the sequence unadvanced, while a successful send uses the same sequence, resize flag and notification. The stepper's input revision, stale-event and disabled gates, option ordering, public widget schemas, acknowledgments and draft state are untouched.

## Exact application / rollback

- Latest Desktop `60b0612f74337388fe4d42dd172a5083cd7d6db6`: `533ca65d278b52f9e08f4aeec408af3a7e9cf884 → 13c67358c826987660b114d4ecf759875341a804`.
- Clean historical `8814d334d39484e34da734d324d1e34ff415cc53`: `b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 → 64097a043b8cdeaf9f086b3fc480b8a28fcaaa11`.
- Dot `0125b83fbd60c4d2c596d616cecbf3ccc89584c7` through #0921, 111 exact historical Desktop applications checked and reversed: `4e01fc6dbb4663c1c392244a946f5d44afe888aa → 0f10352dc9b40ad620397e4fbfdb3d911bf154b6`.
- Single patch with strict forward and reverse and exact restores. Optional R18 commutes (`62ec6fe0b8cdcde4074d3f166691cbc1020bd9fc` both). No remote writes.
- SHA-256 `3bce38d46dffd6923de4ea1fd500beed983c3f77c81c7985568c9d6de2785f37`.

## Focused native Rust A/B

Ran the same actual WidgetAction source, production view factory expression, `act/send_action`, wire action variant and stepper scrub/revision functions as a normal Rust binary **without cfg(test)** for all six trees. Rebuilt each with cfg(test): **6/6 × 6**, including the retained capture test seam. **1,152 deterministic action/owner/serializer traces per tree in each mode**, SHA-256 `125582b8e9301c121dcfcc64c381495a5c5b885982506a6afc21237d27891282` identical. Includes names changed after render, dead view with a same-ID replacement, nested/Unicode/row/null values, reject-then-retry/failures and stale stepper release. **8 compiling local negative probes** detect lost names/owners/payload/sequence/resize, stale release and reintroduced allocation. The native allocator probe counts **2→1 calls for construction** (name allocation remains), independently of the semantic digest. This is scoped to the constructor in the fixture and not a full-GPUI object size, RSS or FPS claim.

Typed weak-view/App/queue doubles model GUI and extension process boundaries; no GPUI window, child process, real clipboard/device/network or Desktop benchmark. To rerun: `bash run.sh SOURCE...`, set `PROTEUS_RUST_ENV` and `PROTEUS_TEST_RLIB_ROOT` for the matching cached Rust dependencies. `bash mutate.sh PATCHED_SOURCE` changes only disposable fixture files.
