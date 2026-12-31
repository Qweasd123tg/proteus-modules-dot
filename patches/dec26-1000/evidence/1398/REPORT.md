# Gallery projection certificate V2: HOLD pending ordinary control
Base TUI ce0fb189766649bf7780018b6e11c98e517b1fb9 cumulative root. This is a replacement for unaccepted V1, not another patch; V1 native unit27/27 but integration canceled after peer found correctness issue. No shared edits/build/push.

- Delta against exact applied V1: candidate-v2-delta.patch SHA256 c8e0e5ed59b26a316415ba0f7b3ca41f74fb09090358444665e31f3507a65de1, stable patch-id 71165c8e3ca84a867dc50eb8edcfa9dd57a384ad; current root apply-check passed.
- Complete replacement against exact pre-V1 inputs (includes V1 integration hunk): candidate-v2-full.patch SHA256 605f72b7cc2dce35b9249f0e9f680e891abfe63e75123ffc968dfdc521dadbdc, stable patch-id 802acd2746f995ba8aa775949ad25e69c17205b8; isolated exact-preimage apply-check passed.
- Paths (pre-V1 -> final): packages/cli-rs/crates/tui/src/media/model.rs 79876e2d7ee21a54ff4c1abb3de3604414a65b34 -> 42fadf64c276be356096ba4ab4c8ff09958ee12c; scan.rs f9ccaea1af6c3b27cf0762cbacaed49da9967e43 -> 4bf9e3efae2281307650b257cb3872598aa9c108; viewer.rs b54825e4e3038bdca21a538a74e3de821df752d3 -> ce355109ab31b878d5faecdba495a4e24d787719; tests/all/media.rs pre368db60b8ee613d73285fd636fc0ed1aaf04b4b7 -> ed4625d2d9082a234b25e9cd5f7841b9136dfc71 (unchanged from V1). V1 delta preimages scan03fccf... viewer884f37... model unchanged.

## Correctness correction and exact scope
Peer discovered content_key's existing thread-local approximate memo (id, URI length, tail64) can preserve stale hash if same length/tail/different prefix, then clear >=1024 entries due another tile; original next selection sees corrected key/dedup while V1 would skip indefinitely. Additional edge malformed data URI missing memo can fail decoding, then unrelated valid source with same approximate tuple inserts without clear; next malformed lookup returns valid key. Neither behavior should be changed by optimization. V1 stamp alone insufficient.

V2 saturating thread-local KEY_EPOCH increment only alongside existing keys.clear (same threshold, lookup/insert order and keys), accessor returns None at max. Stamp captures epoch + V1 exact scan token/flushed state revision/monotonic found count. On successful projection, selection_certified checks final epoch equals captured epoch; if selection self-evicted, external eviction happened, unknown/max, no stamp. Any unresolved data URI fallback also rejects certification, including selected current query. Detection uses Arc::ptr_eq of returned source and input URI plus data: prefix: only actual fallback returns input URI Arc. Successful memo/hash or file-path precedence returns separate canonical key; non-data URI fallback deterministic. Existing selection uses identical const=false path, with same calls/iteration/current lookup order. No new cache, no source URI retention, no changed memo/hash/format/security/public contracts, no extra key lookup; Viewer holds tiny token only. New stamp assigned only on successful viewer selection before paint callbacks as V1. If paint/filmstrip itself clears memo, next gallery stamp misses; if no clear and every previous lookup succeeded, same source queries would be memo hits and not insert. Invalid previous lookups forbidden because later insertion could otherwise change output. User movement selects an item from exact previous deduped list; it was looked up by preceding selection already. File path precedence independent of memo; duration/filmstrip paint still runs each show. Viewer never crosses threads (Rc UI owner), so per-thread epoch exact for its lifetime. No native runtime claim yet.

## Proof
Actual pinned model code and extracted Scan/Revert/arrange/helpers, CPU8 release-style rustc -O source harness. 10,368 gallery/selection steps equal old/new (scan state/head/revert/held/EOF/changed row/revision/found/no revision/missing selection/user movement). New direct actual model test verifies:
- warm A memo then B same id/length/tail/different prefix, reference A dedups B, then external real 1024-entry eviction -> B + reference A now two distinct; epoch changes.
- malformed unresolved data URI and valid same tuple insert with no eviction; cert denied malformed before this; actual original memo collision then returns valid key.
- unresolved selected-only current source cert false; self-eviction via 1025 valid IDs cert false; max/None explicitly rejected in stamp test.
No mock digest shortcut. Actual test body extracted and run successfully; native root still needed. No user data.

## A/B
Final bench compares original named V1 selection implementation (same V2 source model/content_key with epoch increment only on clear) versus V2 certificate model; ordinary warm selected keys do not clear, and source host mocks UI/Store wrapper, not full app. 7 fresh pairs of ten continuing text-only pages after successful projection:
- 1MiB synthetic inline encoded+1 archive .2084ms -> .988us; VmHWM6644 -> 6524KiB
- 4MiB+1 3.233ms -> 1.026us; HWM26284 -> 18036KiB
- 1MiB+100 .631ms -> .840us; HWM6924 -> 5836KiB
- 4MiB+100 2.177ms -> .922us; HWM22300 -> 18124KiB.
10 -> 0 complete projections. CPU tiny after below schedstat resolution (not 0 CPU claim); source stage only, encoded payload synthetic valid base64 but not valid-image rendering/FPS. No frequency or whole app claim.

Ordinary continuing 128B+1 wall B/A .156, +16 .030. Growing new-media fallback start1 and16 CPU .705/.941 (A/A .707/.941), no stable regression in growing case. One-page ordinary no prior stamp (8192 small synthetic pages per bracket, 7 pairs):
- first media-free: wall .990x vs AA1.068x; CPU1.000x vs AA1.105x
- first new media: wall1.421x vs AA1.047x; CPU1.432x vs AA1.013x
- EOF: wall1.103x vs AA1.054x; CPU1.097x vs AA1.064x.
Earlier V2 direct controls first new media wall1.072x / CPU1.110x vs AA1.006x/1.077x (separate initial variant was triple epoch read; final variant one expected-epoch final comparison). Host A/A ranges broad, ordinary loss ambiguous, strict ordinary confidence NOT established. V2 is correctness-fixed source candidate but HOLD, no publication/count or additional refinement. V1 must not publish separately. Native root may later decide based on actual ordinary UI evidence.

## Native gate if accepted later
cargo test -p opencode-tui --lib selection_certificate_observes_memo_evictions_and_unresolved_data
cargo test -p opencode-tui --lib media_page_projection_certificate_changes_only_on_possible_item_changes
cargo test -p opencode-tui --test all media::media_viewer_keeps_selection_through_media_free_pages
cargo test -p opencode-tui --test all media::
Actual body/integration contain supported rich-media command (not session.undo). Existing V1 integration stopped, no V2 native tests claimed. See previous V1 report for underlying projection invariants. No further source design without better ordinary evidence.

Artifacts: edit.py full.py build.py main.rs fixture.rs parity.txt bench.txt controls.txt controls-single.txt, candidate-v2-{delta,full}.patch, initial data/control patch archived for negative evidence.

### Absolute ordinary scale (requested final control; no further product change)
The initial ratios-only log cannot yield raw durations. One repeat of the exact same first-new-media test printed per-page old/A-A/new/old absolute wall and CPU ns for the seven 8192-page brackets (controls-single-absolute.txt). Host varied greatly between batches; new ranged 6.957–16.169us wall and old bracket reference approximately 8.077–12.279us. Detailed medians recorded below after calculation. This repeat is inconsistent with the previous apparent slowdown and does not establish robust ordinary equivalence. Continue HOLD.
- wall: median old bracket reference 9.348us, new 7.855us, A-A middle 10.296us, median paired B/reference 0.772; old range 8.077–12.279us, new range 6.957–16.169us.
- CPU: median old bracket reference 9.289us, new 7.803us, A-A middle 10.250us, median paired B/reference 0.793; old range 7.987–12.287us, new range 6.836–16.198us.
Disposable source binary deleted.
