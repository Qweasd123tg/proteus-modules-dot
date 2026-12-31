# DOT 1415 — Desktop: share a ready, large duplicate draft-image preview

**Verification:** isolated measured phase + native semantic gate passed. Application-level RAM, FPS, playback on a physical GPU, and real duplicate incidence remain unmeasured.

## Source and scope

- Proteus-desktop current main `d8be13bd603ce4307ec108d38172403882690790`.
- Product file: `src/ui/chat/attachments.rs` only.
- Exact standalone candidate: [PR #3221](https://github.com/Qweasd123tg/proteus-modules-dot/pull/3221), immutable head `f95f944f63e2850b3464e799c6d4057fe419728d`, [corrected patch](https://github.com/Qweasd123tg/proteus-modules-dot/blob/f95f944f63e2850b3464e799c6d4057fe419728d/research/architecture-500/candidates/desktop-draft-preview-v3-native-pending/rebase-d8be/candidate-clean.patch), 21,187 B, SHA256 `d9e98cb058a1d6638eb60c0389e7c0ce8dc60c3b9852b61def9562df6d83fb34`.
- Exact source Git blobs `75b9a5fa14a6fe883dd2237a984964f87c0ef854` → `9e08d1609952673565807f7ff3e6084b31a2a5ee`; all 10 hunks independently applied/reversed at declared offsets. The previous 99b native run failed only because one synthetic test tried to consume an indexed non-Copy Attachment. The correction uses `images().into_iter().next().unwrap()` in that test; product code and historical measured fixture are unchanged. Do not apply both versions. No app main, pins, contracts, wire or GPU changes.
- Historical phase: composed Desktop `640c101dd84a7333fa5d7c69e92f236d7501d243` + accepted predecessors; original clean base `032b25c6a1210e45c83b0fa44da62b2840ca273e`. The current hosted run tested the clean d8be source plus four disjoint candidates, not a new performance run. Decoder fixture provenance remains in the [evidence manifest](https://github.com/Qweasd123tg/proteus-modules-dot/blob/f95f944f63e2850b3464e799c6d4057fe419728d/research/architecture-500/candidates/desktop-draft-preview-v3-native-pending/EVIDENCE-MANIFEST.md).

## Change

Drafts keep independent encoded Arcs, occurrence IDs, names, budget, preview cells, send/queue/restore and wire occurrences. Admission borrows only a nearest same-name/length weak predecessor for inputs ≤64 KiB. After the existing serial loader reservation, a live, successful predecessor must already hold ≥1 MiB of decoded thumbnail raster; only exact encoded-byte equality shares its immutable Bitmap. At most one ≤64 KiB comparison per added occurrence, three at maximum draft count. Cancellation, pending/failed/removed/out-of-order predecessor, large source, small raster or mismatch use the existing independent decode. No second search, global cache, raw-source alias or changed playback identity.

## Measured benefit (phase-local)

Real pinned decoder, source-linked serial reservation-body fixture, separate System and Counting builds, 16 legal inputs × two phases. Two 288-row System trials (576 rows), 32 counting rows, 27 separate fresh memory processes. Full parity for content/delays, exact encoded ownership, budget/errors, order/pending/failed/removed/nearest-only controls.

Legal target: four same-name copies of a valid 32,916 B GIF, 128 frames of 180×180. Original encoded ownership remains 131,664 B. Decode attempts **4→1**; unique immutable raster **66,355,200→16,588,800 B** (−49,766,400 B, **−47.46 MiB / −75%**); requested allocation calls **1,106→284**, requested bytes **67,214,936→16,804,230**.

| Combined 18 triplets | Old | New | Paired B/A median | A/A median | B wins |
|---|---:|---:|---:|---:|---:|
| Four repeated GIFs, wall | 183.177 ms | 37.273 ms | 0.231 | 1.151 | 17/18 |
| Four repeated GIFs, CPU | 181.592 ms | 38.132 ms | 0.235 | 1.173 | 17/18 |
| Two repeated GIFs, wall | 88.998 ms | 35.513 ms | 0.414 | 1.171 | 18/18 |
| Exact-cap 64 KiB same large, wall | 218.115 ms | 43.124 ms | 0.225 | 1.334 | 18/18 |

A is the mean of each pair of old controls; paired ratios need not equal the ratio of reported medians. Fresh process memory with target retained: Pss_Anon **65,532→16,928 KiB**, paired reduction 48,604 KiB (9/9), equal 724 KiB baseline; VmHWM **68,274→19,732 KiB**, paired reduction 48,568 KiB (9/9). HWM includes source generation, allocator and entire fixture, not an isolated decoder peak. Historical fresh-memory logs are individually hashed in the evidence manifest; their aggregate is reported from the preserved phase report, not a fresh d8be memory run. The two complete System CSVs and Counting CSV were independently hash-verified and phase statistics recomputed.

Ordinary controls: four distinct PNG combined wall/CPU paired ratios 0.978/0.993 (A/A 1.226/1.266); original adverse signal did not persist on unchanged repeat. Exact-cap late mismatch 0.993/1.001, all decode; over-cap same/distinct 0.969/0.961 and 0.911/0.936. Small cost remains on same-name unequal-length admission (0.620→0.744 µs wall; CPU 0.635→0.730 µs); complete preview 22.888→21.221 µs, paired 0.954/0.952. Above-cap 903,635 B late-different GIF control noisy 1.177/1.141 combined vs A/A 1.285/1.267, 8/18 wins; no acceleration claim. Full controls retained, not removed. No claim of zero cost or all-input improvement.

## Native semantic gate

[Run 53036439957, job 164225139221](https://github.com/Qweasd123tg/proteus-modules-dot/actions/runs/53036439957/job/164225139221): Ubuntu 24.04, Rust 1.100.1, locked serial `proteus-native` test bin, `--no-default-features`, unoptimized test profile. Actual fresh ELF 270,995,568 B, SHA256 `9a451692003bb0344d00cd44b1ed543bfe6a5719c51c183aa4459cdea8d7d31b`; build 36m58s, ldd no missing dependencies. Exact patch/source/lock manifests before and after, same test ELF, reverse all four patches and restore clean d8be source verified. 1,922 tests registered; **40 exact selected tests passed**, no failure or ignore; GIF group **14/14** (attachments 9, render-image scene ownership 4, raw token eviction 1). Headless native GPUI, not physical pixels or GPU.

- Attachments: `a_predecessor_requires_live_equal_sources_and_a_large_successful_preview`, `async_draft_preview_follows_draft_owners_not_the_send_worker`, `delayed_remove_targets_an_occurrence_not_its_old_slot_or_contents`, `draft_takes_what_the_host_accepts`, `duplicate_drafts_keep_independent_sources_wire_occurrences_and_limits`, `filename_and_bytes_survive_moving_the_draft_and_removing_its_preview`, `image_picker_cancellation_is_silent_but_failures_are_reported_without_paths`, `image_picker_owns_one_pending_prompt_and_cancel_allows_reopen`, `paste_routing_matches_gpui_text_including_mixed_entries_and_paths`.
- Renderer scene: `a_portrait_bitmap_cannot_grow_past_its_landscape_frame`, `a_replayed_cached_scene_owns_its_bitmap_until_unmounted`, `a_same_key_reload_leases_the_new_img_source_instead_of_the_old_bitmap`, `replacing_a_painted_scene_key_releases_the_previous_bitmap`; raw `raw_paint_frame_cannot_keep_an_evicted_token_loadable`.
- Job raw stdout SHA256: attachments `89592a954786bc118b4e98d19146dbac7cd22be18d833707bf08107fd4d467b7`; scene `f5aa32586dffd5cb170c183406bc3cd9e444f21453dcac4dd4c6a49e5aefc6a4`; raw `b7c7fb6cb44f43b152f8428042f34d5f95777a1e08d73a34e6c15b43eb44c641`. All three stderr empty. Final receipt: `40-exact-pass restored-clean=true`.

**Remaining boundaries:** gains are conditional on a ready, equal, sufficiently large raster from an eligible independent encoded occurrence; actual duplicate use, full Desktop memory and gesture-to-visible latency, GPU scene pixels/playback, shipping release/default allocator remain outside this gate.