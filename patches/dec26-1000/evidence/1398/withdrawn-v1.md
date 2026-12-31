# Gallery scan projection certificate: source GO conditional on native gate
Base TUI ce0fb189766649bf7780018b6e11c98e517b1fb9 cumulative root. AGENTS read. No shared edits/build/push. Exact apply-check:
- packages/cli-rs/crates/tui/src/media/scan.rs f9ccaea1af6c3b27cf0762cbacaed49da9967e43 -> 03fccf823e20f88421b202c07c5cd8d59408c17b
- packages/cli-rs/crates/tui/src/media/viewer.rs b54825e4e3038bdca21a538a74e3de821df752d3 -> 884f37fd3ee6fa947f23f1e5083b6c07bc70d29b
- packages/cli-rs/crates/tui/tests/all/media.rs 368db60b8ee613d73285fd636fc0ed1aaf04b4b7 -> ed4625d2d9082a234b25e9cd5f7841b9136dfc71
candidate.patch SHA256 c4b92f609abfc816bb2567201f6a4e7bb6510135849e1c73bf43d9c81df3f7e8, stable patch-id d7c2646adf8724947f4c47f1dc8af5f537b4d9f0.

## Actual reachable route and minimal work
session.media.view is supported by current policy (not disabled like session.undo); rich_media + has_media dynamically permit it. Existing integration dispatch in media.rs. When existing viewer follows a scan, scan::merge drives show after each page (200 rows). Even media-free continuing pages cause gallery -> Scan::items -> loaded -> message_media/reply_media -> arrange -> selection. For inline data this copies encoded attachment bytes into MediaItem and computes canonical hashes again; archived refs metadata cloned. Minimum on media-free pages with unchanged state is retain already-selected list, refresh scanning/count/filmstrip (same exact calls) and continue fetching/checking.

ProjectionStamp only owns a tiny Rc<()> identity (no media), plus flushed store revision and monotonic found_count. Scan::new creates a new identity; merge replaces on kept group, held group, boundary movement, possible head assignment, or EOF (including held fallback). A continuing empty page retaining head/boundary cannot change arrange inputs. This is not a row count approximation. Same state revision required; Data::flushed_revision gives None inside write batch, stamps absent on None/max counter. Counter arithmetic follows existing state revision/found_count monotonic lifetime; no new wrap policy. Store Data::write flushes before consumer callback; State::remember/edit_info touch INFO, pending admit/update/remove touch PENDING, message mutation touches CONTENT/SHAPE (same row updates included), cursor/window/eviction still guarded by Scan::current. Every show repeats same current guard. Found map never removes entries and found_count increments only first found, home is immutable LazyLock + startup local. No mutable global settings are in loaded/gallery projection; rich media toggles pause scan as before.
Viewer holds stamp only after successful index selection and current item replaced. If the current file is not in new gallery, previous list retained and stamp cleared. Follow clears stamp. User selection still uses existing list and indices, exact source equality/duplicate behavior unchanged. Stamp set simultaneously with items/index *before* paint callbacks; no state/scan RefCell borrow held through paints, and reentrant update installs new stamp. Fallback window unconditionally projects (no stamp). Reusing successful stamp calls same update_progress(scanning, paint_count, build_filmstrip). Reading/current checks, task/EOF errors, cancellation, retries, scans, user selection, render and progress not skipped. One small allocation per conservative projection change; viewer retains only identity not old data.

## Source A/B
Exact model.rs (current source), ProjectionStamp/matches, Scan::projection_changes/stamp, Revert, arrange, selection generated types pinned and extracted Rust source; simulated Scan/View host on CPU8 rustc -O. No native App/render/HTTP/decoding pixels/real session measurement; host outer current/read/paint not timed. 10,368 complete source steps compare gallery item order/full item equality + selected index incl absent/staged boundaries, held+EOF, changed same loaded row bytes, new scan source identity, no revision, file-found version, missing current and user movement. Native unit adds explicit guard cases incl None/max; native integration tests actual supported viewer surviving two text-only pages and final older image, count/selected/gallery order. Needs native gate.

Ten continuing media-free updates after successful warm projection, 7 fresh old/new process pairs, median per-page wall and peak VmHWM:
| Loaded synthetic encoded inline data + archived refs | wall old -> new | peak KiB old -> new | projection count |
|---|---:|---:|---:|
| 1MiB,1 | 172.742 -> .937 us | 6648 -> 6540 | 10 -> 0 |
| 4MiB,1 | 2818.363 -> 1.230 us | 26348 -> 18040 | 10 -> 0 |
| 1MiB,100 | 940.957 -> .919 us | 6984 -> 5832 | 10 -> 0 |
| 4MiB,100 | 2561.052 -> .854 us | 22316 -> 18200 | 10 -> 0 |
Synthetic base64 encoded payload legal for media projection; not a decoded/valid image-pixel performance claim. No full app/FPS/RSS gain or ordinary inline size/frequency claim. The 4MiB extra candidate ownership allocation per repeated full gallery pass is removed directly by source proof. Memory HWM includes warm setup and is OS/noise dependent. CPU delta for tiny new passes below sampled schedstat resolution, no 0 CPU claim.

Ordinary 128B continuing empty page 1 archive B/A wall .169; 16 archive .034. Growing pages always fallback and preserve projection; 256 updates start1 archive median wall1.019x and CPU1.000x, start16 wall .981x CPU .947x (A/A noisy). Final 8192 isolated ordinary single-page old/old/new/old brackets each 128B+1 archive, no prior stamp, medians: media-free first wall .984x vs A/A .989x, CPU .952x vs A/A .952x; new media first .804x vs A/A .931x, CPU .815x vs A/A .939x; EOF .995x vs A/A .999x, CPU1.000x vs A/A1.1x. No stable material ordinary fallback regression in this phase; no outer host timing claim.

## Native gate required
cargo test -p opencode-tui --lib media_page_projection_certificate_changes_only_on_possible_item_changes
cargo test -p opencode-tui --test all media::media_viewer_keeps_selection_through_media_free_pages
cargo test -p opencode-tui --test all media::
Also smoke with changed same-row media/inbox and in-flight page while viewer open; stamp guard unit and source parity cover model, native store same-row invalidation still desirable. Baseline UI tests can be stale from disabled commands; do not relax unrelated policy or count before gate.

Artifacts edit.py integration.py build.py main.rs main-v1.rs model.rs fixture.rs parity.txt bench.txt controls.txt controls-single.txt. Own binary disposable. Source GO only when root approves exact native gate, not published/accepted count.

> V1 withdrawn/HOLD: peer found approximate content_key memo can change canonical dedup after external 1024-entry clear even if state and scan unchanged. Do not publish V1. V2 research addresses exact memo epoch and unresolved-key rejection, but its ordinary first-new-media control remains ambiguous; V2 HOLD report in replacement artifact. No accepted count.
