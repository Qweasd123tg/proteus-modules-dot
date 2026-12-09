# Wave 85 — lazy composer view creation / detach source gate

Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`; Dot `c1346ea525cc78b10154b1be26e55bc7f9aea900`. Exact candidate Git blob `74c55d90e58865e8a5460848eb392d7b8e624f18`, local SHA-256 `79281d1bd98f8153f47387632fce06593b813526ea736a56ac55060966a7e4dc`. Checked exact-source predicates against connector content; source-blob list below.

**Verdict:** no blocking source-level reentrancy, borrow, or rehost defect found. Still candidate, not ready. This audit did not compile/run Rust, open a window, or execute a fixture. No new product change.

## Construction and first paint

- Cargo.toml:11–18,35–36,76 pins the audited vendored gpui-fast path (also the test dependency); edition is 2024. Candidate's get_or_insert_with mutably borrows only composer_views; closure reads distinct composer field and the supplied Context, not all of self. Owned cloned wrapper handles end that field borrow before update_send_button borrows self. This is a source ownership proof, not compiler output.
- gpui-fast app/context.rs:757–784 delegates to App; app.rs:3520–3533 reserves a distinct child entity, invokes the constructor, and queues EntityCreated. In either new constructor the closure stores handles/initial booleans only: composer state is not read/updated, Chat is only a WeakEntity, no focus/subscribe/observe/spawn is called. Candidate keeps those type implementations private to composer.rs; the complete Wave84 exact scan found no external references. GPUI's typed per-TypeId observer queue has no registration for these types in the tracked application. No unverified cross-thread call or I/O is needed.
- gpui-fast view.rs:231–243 renders Chat in an entity update; app.rs:3492–3503 does end_lease_erased before the App update returns. While the parent lease is active, nested App::new and the child reads/updates cannot lease the parent; app.rs:1501–1517 flushes only the outer pending update. EntityCreated itself sets the creation-window mapping and typed observers only when drained (app.rs:2467–2491). In retained.rs:1524–1546, returned child elements are laid out after render_view returns, not while the parent entity is leased.
- Parent still projects Send state and inline input connected before returning either child. Any prior synthetic draft/connection changes are already stored on Chat/Session; the previous button cache was only a rendering projection. render_input_box still sets both before first visible content, not by depending on a dropped notification. Potential extra first child invalidation when old code had hydrated the button before mounting is not a correctness regression; frame count and actual timing remain unverified.
- Read-only dispatch in chat/view.rs:162–214 is unchanged. Its focus handle was already on the saved binding and no composer markup is emitted. All pre-render creation of TextareaState and subscriptions is unchanged; this is not full editor laziness and does not alter configuration/network behavior.

## Detach examined in three states

1. Before first compose render: Workspace::detach_tab (windows.rs:499–575) moves the same Chat only after successful platform creation, drops its source-map entry, adopts/rehosts in the destination, and focuses before any wrapper is built. Chat::focus uses the retained TextareaState or read-only binding directly (chat/mod.rs:636–643), so None cannot block focus. Later destination render creates wrappers for that same editor.
2. Already mounted: the view pair remains in that same Chat with the same entity IDs; both only carry the current state entity and/or weak Chat (no stored Window). Every actual markup render receives the current window/theme. Chat::rehost still updates window_handle, re-subscribes composer events and visual observations, preserves draft/selection, and calls TextareaState::rehost (chat/mod.rs:539–565). gpui-base input/base/state.rs:1072–1112 clears old window listeners/transients and binds the *same* focus handle to the new window without resetting text, selection, or undo. Source/destination update in one application turn is unchanged. No source-level reason for duplicate registrations or stale ownership; Native window-system routing with a still-current old platform frame remains a native test, not a source guarantee.
3. If opening fails, Workspace returns before removal/rehost (windows.rs:528–535); lazy-wrapper state is unchanged. Saved child detach uses the document rehost path (chats/subagent.rs:200–216), not a model/Core resume or new writer.

## Minimum acceptance before promotion

1. Pin product and dependency sources, then run:
   - `cargo test --locked --offline -p proteus-native composer_views_project_state_on_first_render_and_keep_identity`
   - `cargo test --locked --offline -p proteus-native saved_chat_is_lazy_without_pump_or_session_commands_and_retains_final_state`
   - `cargo test --locked --offline -p proteus-native retained_readonly_detach_is_atomic_when_the_window_opens_or_fails`
   - `cargo test --locked --offline -p proteus-native unchanged_chat_render_does_not_notify_the_thread_view`
   These existing/candidate tests prove only their seams; the first directly builds composer markup rather than laying out both child views; the existing detachment test uses an inert document, not active native input.
2. Add/run one full actual synthetic Chat layout in a two-window GPUI test: first detach an already-created but unmounted chat, then repeat after initial mount; also inject destination-open failure. Start with a synthetic nonempty draft, selection, and latest connected=true, and verify first layout has an enabled send button (do not press it); input and button IDs settle once and remain the same after mounted detach; editor entity and focus handle never change. Test toggling connection/queue state before first render and after detach, typing/undo once in the destination, and no source-window input focus after its first repaint. A saved child should stay composerless over render/detach/reopen. Verify no recursive entity update, context-borrow panic or steady invalidation loop. If the unmounted path cannot be made through public UI deterministically, use an existing in-process test seam, not a custom production behavior.
3. One paired native smoke in isolated HOME/XDG, baseline without W84 and candidate differing only by W84; local synthetic transport, no provider or human data. Test actual visible draft/selection and focus after detached Wayland placement (or X11, label accurately), including active IME composition when available and close destination/return to source. Existing chat-spaces fixture is a starting point, **not sufficient unchanged** for saved-child success: exact Desktop calls GET /history/page (src/api/mod.rs:138–144), but the exact fixture only implements /history/tool-state and other named routes. Add a fixture-only inert tail-page response and route assertions, or use a supported isolated stock stub; don't relax production checks. No FPS/PSS assertion without additional paired measurements.

## Exact source blobs
```
Cargo.toml bfd45cfa07cf41e132937a71c0a6fc6705fa422b
src/ui/chat/mod.rs 8852e40a9da7b7c167302853617dcc1dc77b5af9
src/ui/chat/view.rs 2c079050b827fc35e9d2674bed7b00874618355c
src/ui/chat/composer.rs 4ad7836b419374a768e9112ba6b1ae6992fe5b37
src/ui/chat/readonly.rs cde7a786869fb7f30f8e990a796af8beb87fa6c9
src/ui/chats.rs 096a4701d456cec713540cc123f2518c698a7126
src/ui/chats/subagent.rs 8ea646ba70caa21905481cf75aa39cec9d62cca6
src/ui/workspace/windows.rs 13a68561fa33c0ccbfdb3dc0af517523c5a2cec9
src/ui/workspace/windows/tests.rs ea1c7682f19789647515642a8613f52d650f7efd
src/api/mod.rs df46af606b9ff1f47c873f75eb5867bbc00d1037
vendor/gpui-fast/src/app.rs 603050f7b6b6d304325346b4873f67ede38bcb38
vendor/gpui-fast/src/app/context.rs be58a3f413c40f59b8c29358d1413690beba07f0
vendor/gpui-fast/src/app/entity_map.rs 7a5e45029990d7bf4ed4dcd556d29fe9cade8e6e
vendor/gpui-fast/src/view.rs 59c357c87377a6fbdaba6c26bb65f50f68632ced
vendor/gpui-fast/src/fast/retained.rs bf925f141b00d68f0b180c3c0187f1304d20fa1a
vendor/gpui-base/src/input/base/state.rs 429a05ddd5defef3c15a8f2a4a1a53b9786f446c
examples/performance/chat-spaces/fixture.py 02b2cc65688c23eb42e899bc3a9c35fa0bc0c522
```
