# Wave 88 — extension session-interest ordering / reload source gate

Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`; Dot `b5bd2339af2701dd3beb272c68fc46e8c297d45d`. Exact candidate Git blob `89e86a9c4a881448d334f6191b7daac7f1b5dfe4`, SHA-256 `5b4679477535862dfc2d54707011b29004fc85189c546adc2b6e690c73a5137d`. No product edit, fixture run, Rust compilation, or real chat. **No blocking source defect found; keep as candidate until an actual GPUI/NDJSON delivery test.**

## Skipped read: what it does and does not mutate

- `src/ui/extensions/host.rs:367–404,502–504`: session_dir selects an immutable bound/space ChatKey or reads Workspace to choose the dynamic root/command key; rejects content-only and non-session lifetimes, Codex and empty paths; copies a valid PathBuf. Workspace's space_root_key merely reads ChatSpaces.active_root and falls back to active_chat_key (workspace/spaces.rs:48–53, chats.rs:41–43; tabs/src/spaces.rs:31–33). The active keys are parsed, not resolved/loaded. It does not touch the filesystem, a provider, process, retention, queue or cursor; it cannot lazily load a chat or register a new binding.
- GPUI read is not bookkeeping-free: app/entity_map.rs:292–300 adds the workspace to the accessed set; fast/dependencies.rs:749–761 adds a dependency only while a recording is open. For normal frames Window::draw is inside update_window, and App drains queued effects at outer update end (app.rs:1501–1517,2302–2316; window.rs:2108–2124). Rejected event receipt therefore has no semantic dependency on reading the workspace to build a view. A temporary weak upgrade of the same emitting Workspace is not an ownership lease: the delivered callback already holds that entity (app.rs:1611–1636). No current-window, focus or visible scope is modified.
- GPUI subscription lifecycle stays the same. app/context.rs:94–108,876–890 retains the subscriber solely on its weak receiver being live, not on our callback reaching the old session_dir check. app.rs:2435–2444 filters by event type, unchanged. Candidate doesn't add/drop subscriptions or alter deferred queue, registration order or handles. It only skips looking up the address for updates the current receiver won't consume.

## Reload, ordering, and dedup

- Critical counterexample to a constant flag or removing the listener: Runtime::reload replaces self.extension in place (runtime.rs:283–305), and Runtime::stop resets the cursor and announcement flags (runtime.rs:518–538) but does **not** recreate Scope or its subscriptions (scopes.rs:433–437). A retained off/State-only scope can receive entries immediately after a new package opts in. The reviewed candidate passes a predicate that reads the current Runtime for **each** callback; no captured manifest and no conditional registration were added.
- `Manifest::accepts_session_update` (manifest.rs:54–56) is a synchronous predicate on existing fields; it has no effects. Old and new sequence are `address_matches && wants_update && cursor.admit` vs `wants_update && address_matches && cursor.admit`. Neither predicate changes state; no await/re-entrant call lies between the two. Only matching wanted events move the same EventCursor (strictly higher ID, scopes.rs:39–50); if two workspace-local scopes see the same matching ID, the first still sends once and the second still drops it. A rejected entry does not reserve its ID. Tool projection, outgoing context/session_dir, FIFO registration order, package restart snapshots, scope pruning/close, ContextChanged and NavigationChanged remain unchanged.
- This does not stop Workspace from building its upstream SessionChanged payload, and does not suppress updates to hidden scopes whose manifest actually subscribes. It removes only address reads and temporary paths of opt-outs and state-only entry rejections.

## Single native acceptance plan (existing fake only)

Extend the test next to `actual_scope_bootstrap_seeds_each_context_after_context_and_snapshot` in scopes/bootstrap_tests.rs. Reuse its Scratch NDJSON logger and TestAppContext. Give the two synthetic Workspace entities hosts for the same valid fixed Proteus path using the existing `Host::for_space(ChatKey::Proteus(...))` pattern in the second test; an empty default Host has no Core address and would silently never subscribe. Use different fake contexts with the same session plus a wrong-path event. No real backend or model, network route or proprietary chat should be used.

1. Create both live scopes with a fake package using `session_events=false`; emit State/Entries from the Workspace emitter and confirm the fake receives no session_update. Drop no scopes. Counter existence before reload should show their existing subscriptions remain installed.
2. Use a second fake Installed revision with `session_events=true, session_entries=false`; change the package keeping the scopes. Exercise the existing Runtime::reload path with an isolated registry if feasible; otherwise reproduce the same stop → swap fake Installed → attach fake Process → announce scopes sequence through the test seam and label it as such. Check one normal reset snapshot/announcement; then emit an Entries event with id 20 before State with id 19. State 19 must reach the fake and the duplicate from the other workspace must be dropped. Wrong-path State at a higher ID must not consume the cursor: a later matching lower ID should still be delivered. Repeat with a third fake revision enabling entries; first Entries after that replace must be accepted with the same existing scopes and once only across origins.
3. Capture actual protocol rows with a sentinel after each batch and compare the baseline vs candidate: exact relative types, contexts, addresses, occurrence counts, and tool-filtered payload (if using nontrivial tools). Also assert no scope is added/dropped and no unrelated config/navigation traffic occurs. Do not assume the bootstrap test already covers these deltas: its original hosts lack the addressed Core path. Run the one new test plus existing cursor test on the pinned build once Rust is available. This validates delivery semantics, not frame rate, memory, or factory/install compatibility.

## Exact source blobs
```
src/ui/extensions/host.rs fdbc8d728607e448a5fd22321fb54a7ff8e0c95f
src/ui/extensions/host/tests.rs f49fafaff80186d21c670c35fd39a19e6e83bc84
src/ui/extensions/declarative/runtime.rs 2712342da597021adb07d8be8467d61b73d647d6
src/ui/extensions/declarative/runtime/scopes.rs 88cbdd28c70a0b34e1c5de73e1821acf90396938
src/ui/extensions/declarative/runtime/scopes/bootstrap_tests.rs 881bb9dc22c7f5f66c07c006a2f3b1b3b0fe193f
src/ui/workspace/spaces.rs 8e9627657ddf14b24eb76a4edc979c2b321484a7
src/ui/chats.rs 096a4701d456cec713540cc123f2518c698a7126
crates/tabs/src/spaces.rs 78e451e7768722fcd684493b14994924a8824607
src/declarative/manifest.rs c70c439c06e2cb008febfc25068dde27148d45fd
src/ui/chats/session_projection.rs 8ed607ba5ce8bee58dedb3cd59e0b03ba2da9b02
vendor/gpui-fast/src/app.rs 603050f7b6b6d304325346b4873f67ede38bcb38
vendor/gpui-fast/src/app/context.rs be58a3f413c40f59b8c29358d1413690beba07f0
vendor/gpui-fast/src/app/entity_map.rs 7a5e45029990d7bf4ed4dcd556d29fe9cade8e6e
vendor/gpui-fast/src/fast/dependencies.rs 7ee759fd75a58983a350d3913d7e3d4c3c12e8dd
vendor/gpui-fast/src/window.rs 8e6ea5d1d4c0ac7b1e930b7e70cd4b7a8b531735
```
