# State-frame encode once per admitted Desktop event (read-only handoff)

Remote main verified with main/main comparison: Desktop `640c101dd84a7333fa5d7c69e92f236d7501d243`, Extensions `3c7dc2ac7e807c42d93db4c94d3239df0113e9bb`. Both AGENTS read, all inspected source files verified unchanged vs HEAD. No product source edits, no IPC or protocol/schema/permission changes, no numbered patch. Runtime/IPC implementation belongs to other agent; this is separate from existing A0038 (projection before wire), A0040 (dependency scheduling), A0072 (defer incoming decode), and earlier extension root/source wire payload designs.

## Exact producer and route identity
* `src/ui/chats.rs` (9cb6807b…) and `src/ui/chats/session_projection.rs` (46dd25e2…) construct one owned frozen `SessionChanged{event_id,session_dir,update:Update::State}` and emit it through Workspace. State owns immutable Arc config/pending and exact other fields. Only accepted event classes reach this branch; text delta exclusion remains.
* `src/ui/badges/mod.rs::Workspace::sync_badges` (a6026e9f…) builds every enabled/not preference-hidden badge using `Host::new(...).for_command_chat()`, including rail badges. DeclarativeBadge creates and attaches view before potentially rendering hidden presentation. `src/preferences.rs::ExtensionPreferences` defaults to no disabled IDs or custom hidden positions. Seven actual bundled manifests declare `session_events:true` and a non-hidden badge place: context, mode, model, plan, quota, tps, usage. Plan/TPS `initially_hidden` is presentation state, not omission from badge creation. Conditional cardinality 7 in a settled stock Core window when all seven processes launched and subscriptions pass; not observed remotely on user's current installation.
* `src/ui/extensions/host.rs::scope/accepts_session_event/subscribe_session` (7b1dda51…) command scope is the same workspace-entity-derived string + ':command', independent of package ID. Scope accepts only matching live workspace source/session, and only session-lifetime Core-capable hosts subscribe.
* `src/ui/extensions/declarative/runtime/scopes.rs::ensure_scope` (4b56b40f…) independently checks current window/session, manifest policy and per-process EventCursor before `this.send(Outgoing::SessionUpdate{context,session_dir,update:event.update.wire(names)})`. Multiple scope subscriptions within one process cannot duplicate an event. `src/declarative/session.rs::Update::wire` (c05df37f…) ignores tool-name filters for State. Entries branch can differ and is out of scope.
* `src/declarative/protocol.rs::Outgoing::SessionUpdate` (e68231c9…) fields are exactly type/context/session_dir/update. Same frozen event + exact context/session means byte-identical frame. Different source/context, nonmatching path, new event ID, even equal-looking replacement, differing entry projection: no reuse.
* `src/declarative/process.rs::Process::send` (6a264009…) and `process/io.rs` (65250667…) do one exact bounded serde measurement (16MiB excluding LF), reserve local and shared budgets, allocate premeasured Vec, serialize again, queue, then writer sends/flushes. All seven currently repeat the two passes for identical State. No shared transport bytes. Existing `send_render` metadata/source specialization is a separate path.

## Pinned exact source fixture
CPU3, Rust 1.100.1 -O direct harness with unchanged actual `session.rs`, `context_usage.rs`, `json_size.rs`, exact extracted State-related Outgoing variant and `encoded_size/encode` functions. Pinned real Desktop contract d897559b, proteus-remote, serde, serde_json, anyhow rlibs from existing target; only unrelated transcript struct shell in fixture because State does not construct transcript rows. Actual typed ConfigSummary/ModelOption structure with synthetic offers, same 32k token context state; exact `Update::wire(None)` and `wire(Some([update_plan]))` bytes equal, different context bytes unequal. 15 cardinality/size cases. No actual processes, no queues/admission, no end-to-end latency/RAM/FPS claim. This measures producer encoding/measurement and retained Vec/Arc fanout phase only; linked dependencies were existing debug rlibs, not a release application.

| Synthetic offers | Exact frame bytes incl LF | Seven distinct queued Vec payload bytes today if all overlap | One shared Vec payload bytes | Bytes still written through pipes |
|---:|---:|---:|---:|---:|
| 0 | 805 | 5,635 | 805 | 5,635 |
| 10 | 3,494 | 24,458 | 3,494 | 24,458 |
| 100 | 27,974 | 195,818 | 27,974 | 195,818 |
| 512 | 141,274 | 988,918 | 141,274 | 988,918 |
| 2048 | 566,818 | 3,967,726 | 566,818 | 3,967,726 |

Thus 14 serialization passes -> 2 given seven exact admitted recipients, 4 -> 2 given two. At 2,048 offers with simultaneous queued payload overlap, conditional duplicate encoded payload reduction 3,400,908 B; excludes Arc/Vec header and capacity overhead. Not PSS: if writers drain promptly before next enqueue or recipients are Busy, baseline concurrent retention is smaller. Keeping a strong event memo can increase single-recipient retention while event is dispatched; require bounded publication lifetime and no stale global cache. Worker-side wire traffic, decoded trees, downstream roots remain unchanged.

CPU producer phase, randomized 7 A/A+B triples per case, process user+sys CPU via getrusage (includes tiny process startup divided by loop count). Before each recipient fully encodes; after one encoded Vec shared via Arc<Vec<u8>>, clones ownership only. Median µs per event and median paired changes:
| offers × recipients | before | prototype | paired A/B | paired A/A | wins |
|---|---:|---:|---:|---:|---:|
| 0×1 | 6.353 | 6.316 | +5.68% | +13.42% | 2/7 |
| 10×1 | 24.488 | 20.552 | −0.54% | +7.74% | 4/7 |
| 100×1 | 175.817 | 188.899 | +33.11% | −5.83% | 2/7 |
| 10×2 | 38.616 | 24.707 | −42.18% | +24.85% | 7/7 |
| 100×2 | 225.936 | 118.264 | −49.54% | +2.82% | 6/7 |
| 100×7 | 965.26 | 182.73 | −83.68% | −1.70% | 7/7 |
| 512×7 | 5089.45 | 1069.5 | −79.21% | +6.28% | 7/7 |
| 2048×7 | 24240.25 | 4774.0 | −78.86% | −8.0% | 7/7 |

Single recipient Arc prototype inconclusive/regression in ordinary controls, **not approved** for unconditional use. Must preserve original exact single-recipient path or devise a native ordinary-control-proved admission implementation. The above are phase numbers only, not application speed/FPS.

## Handoff design constraints
A short-lived private receipt scoped to the actual frozen Workspace event, keyed to exact admitted context/session/State identity, may memoize successful bounded length and eventually immutable encoded Vec. Ideally identify an exact same-event fanout roster of eligible recipients before opting into the shared representation; do not infer enrollment merely from manifests or use a guessed count as authorization. Preserve existing per-runtime source/session/permission/manifest/EventCursor checks at the actual send, strict FIFO and per-process admission order, local+global count/byte budget charging each queue *full frame size* and holding permits until write/flush, including Busy/fatal outcomes, no additional queue, no shared lifecycle stop. One receiver Busy must not block other receivers or trigger allocation before its own admission. If first successful admitted recipient reserves, then encode into Vec once, optionally Arc::new(Vec) (avoids second whole-payload Arc<[u8]> conversion copy). Subsequent currently admitted recipients with same exact key reuse length/bytes, each takes same reservations. Cache only successful proof/result; oversize/serde/closed errors retain exact current behavior; never send cached frame to stale or different scope. Drop event-local owner's strong Arc after dispatch; each accepted writer owns its clone until write/flush. No permanent per-session payload memo, no effect on handshake, commands, snapshots, entries/render content or protocol.

To adopt requires full native App/GPUI active Core route with 0/1/2/7 live subscribed workers, source window switch, disabled/initially hidden badges, retired and independent installations, no Core credentials for isolated scopes, concurrent scope owners, Busy local/global queues, frame limit and errors, process retirement/out-of-order event cursor, exact byte transcripts and permit counters, idle/small payload controls. Observe real frame size/frequency and co-queued overlap with actual profile before generalizing. Since runtime ownership and receipt design need coordination, HOLD as read-only architecture handoff; no code count.

Sources and raw A/A+B evidence in this directory. Build used existing pinned rlibs listed in deps.txt.
