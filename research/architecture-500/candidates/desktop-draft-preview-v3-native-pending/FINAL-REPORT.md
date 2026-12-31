# Desktop draft: reuse only a ready large identical preview (V3)

**Status: isolated phase verified; native acceptance pending. Not counted.**

Base Proteus-desktop `032b25c6a1210e45c83b0fa44da62b2840ca273e`; composed verification checkout `640c101dd84a7333fa5d7c69e92f236d7501d243` plus accepted prior patches. File `src/ui/chat/attachments.rs` only. Clean and cumulative independent candidate checks passed in both directions. No application branch, wire, dependency, pin, vendor, GPU, or product deployment change.

## Mechanism and correctness

The actual composer accepts up to four image occurrences and 5 MiB of encoded input. Every occurrence retains its original independent encoded Arc, occurrence ID, name, budget, preview cell, send/queue/restore and wire semantics. New admission only selects the nearest same-name/length weak metadata predecessor when encoded data is at most 64 KiB; it does not compare source bytes. After the unchanged one-at-a-time loader admission and live target check, a successful predecessor must already hold at least 1 MiB of decoded raster (uniform thumbnail frame shape, saturating size arithmetic) before comparing the two live source buffers exactly once. At most 64 KiB per comparison and three comparisons per full draft. Only an exact match shares the immutable bitmap. Pending, failed, retired, out-of-order and nonmatching predecessors take the original decode; no second search, strong cache, original-source alias, or changed cancellation. Each Img has its own element identity/frame index/timer; scene leases retain their own occurrence keys and last-owner Bitmap cleanup remains existing behavior.

This is conditional on repeated eligible image bytes and an already-ready predecessor. Real composer occurrence admission permits the fixture; actual user frequency is unknown. The optimizer does not share ordinary small/static raster owners.

## Exact isolated phase evidence

Pinned image0.25.10, gif0.14.2, png0.18.1, zune-core0.5.3, zune-jpeg0.5.15, smallvec1.16.3, anyhow1.0.104. Actual product source-linked prepare/admission/decoder and immutable frame storage; serial reservation-body fixture, not actual GPU or asynchronous UI. Dual exact parity identical: 16 legal inputs and large order/pending/failed/removed/completed/nearest-only and exact budget/error checks. Separate Counting32, first System288, unchanged same-System repeat288 rows, and 27 fresh memory processes (9 old/new/old or new/old/old triplets). CPU and wall measured separately, no allocator-instrumented timing.

Legal target: four same-name copies of an actual encoded 32,916-byte GIF, 128 frames of 180×180 pixels, below the existing animation pixel limit. Independent encoded ownership remains 131,664 B. Decoder attempts 4→1; exact unique retained raster 66,355,200→16,588,800 B (−49,766,400 B = **47.46 MiB**, −75%). Requested allocations 1,106→284; requested allocated bytes 67,214,936→16,804,230. Four ordinary job receipts add at most 64 requested bytes to the fixture envelope, not an encoded/raster owner.

| Phase, all 18 paired triplets | Old median | New median | Paired B/A | A/A | B wins |
|---|---:|---:|---:|---:|---:|
| Repeated four GIFs, wall | 183.177 ms | 37.273 ms | 0.231 | 1.151 | 17/18 |
| Repeated four GIFs, CPU | 181.592 ms | 38.132 ms | 0.235 | 1.173 | 17/18 |
| Repeated two GIFs, wall | 88.998 ms | 35.513 ms | 0.414 | 1.171 | 18/18 |
| Exact 64 KiB large same, wall | 218.115 ms | 43.124 ms | 0.225 | 1.334 | 18/18 |
| Exact 64 KiB large same, CPU | 202.196 ms | 43.527 ms | 0.232 | 1.315 | 18/18 |

A is the mean of the two old controls in each triplet; the paired B/A median need not equal the ratio of separately reported medians. Fresh memory while target state retained:

- Pss_Anon baseline 724→724 KiB; active 65,532→16,928 KiB, paired reduction 48,604 KiB (9/9), active-minus-baseline 64,808→16,204 KiB, paired ratio 0.250.
- VmHWM active 68,274→19,732 KiB, paired reduction 48,568 KiB (9/9); baseline 3,082→3,208 KiB. VmHWM is whole fresh fixture-process high water including source generation/allocator, not isolated decoder peak; process memory accounting is approximate.
- Exact original encoded bytes retained independently and raster content/delays identical. No general app RSS/PSS, gesture latency, application FPS, or physical GPU claim.

## Ordinary gate

Four distinct PNG preview initial paired wall/CPU 1.181/1.182 with A/A 1.262/1.250; unchanged repeat 0.892/0.888, 7/9 each. Combined 0.978/0.993 (A/A 1.226/1.266), 10/18 wall and 9/18 CPU wins; no persistent material slowdown. Same-name static PNG combined 0.901/0.943; small one and four distinct preview 0.893/0.854 and 0.952/0.969; large exact-cap late mismatch 0.993/1.001 (all still decode); over-cap same/different controls 0.969/0.961 and 0.911/0.936. No acceleration claim for ordinary fallback.

There is a small persistent admission-only cost: same-name unequal-length 0.620→0.744 µs wall, paired 1.127, CPU 0.635→0.730 µs paired 1.168, 12/18 above both old controls; combined actual preview 22.888→21.221 µs, 0.954/0.952, 12/18 wins. Four distinct GIF admission 0.628→0.691 µs; combined preview no stable slowdown. Same-name 903,635 B valid late-mismatch GIFs (above cap, no receipt/comparison) initial combined preview paired wall/CPU 0.850/0.947, repeat 1.255/1.238, combined 1.177/1.141 within A/A 1.285/1.267, 8/18 wins; inconclusive noisy fallback, not an improvement claim. All 32 phase rows and both trials retained. V2's stable foreground full-source comparison regression is structurally removed; V3 passes conditional measured ordinary gate for native verification, not final acceptance.

## Native gate and blocker

Native actual composer async and neighboring scene lease/bitmap verification still unexecuted. Current workspace has 722 MiB free versus the conservative native build minimum 800 MiB; the native trial was not started. It is blocked on approved safe storage recovery/adequate capacity and exclusive compiler slot, not a native test failure. Do not delete evidence or active source/builds to force a trial. Reverify target base and exact candidate before any native application, restore/reverse after verification as required. Target one standard serial native package build (`proteus-native` bin), then test these 14 registrations in the same fresh ELF, no independent relinks:

`ui::chat::attachments::tests` (9):
1. paste_routing_matches_gpui_text_including_mixed_entries_and_paths
2. image_picker_cancellation_is_silent_but_failures_are_reported_without_paths
3. image_picker_owns_one_pending_prompt_and_cancel_allows_reopen
4. filename_and_bytes_survive_moving_the_draft_and_removing_its_preview
5. duplicate_drafts_keep_independent_sources_wire_occurrences_and_limits
6. a_predecessor_requires_live_equal_sources_and_a_large_successful_preview
7. delayed_remove_targets_an_occurrence_not_its_old_slot_or_contents
8. draft_takes_what_the_host_accepts
9. async_draft_preview_follows_draft_owners_not_the_send_worker

`ui::render_image::scene_tests` (4):
10. a_replayed_cached_scene_owns_its_bitmap_until_unmounted
11. replacing_a_painted_scene_key_releases_the_previous_bitmap
12. a_same_key_reload_leases_the_new_img_source_instead_of_the_old_bitmap
13. a_portrait_bitmap_cannot_grow_past_its_landscape_frame

`ui::render_image::tests` (1):
14. raw_paint_frame_cannot_keep_an_evicted_token_loadable

No 14/14 claim until the fresh native suite passes. The async test uses a single dispatcher for the process-wide loader, enqueues A before removal while identical B's distinct original remains, preserves queued send/restore and ordinal removal, and verifies a real 16-frame 128² (1 MiB) completed animated preview shares its bitmap and releases on final owner. Existing scene tests preserve replay and last-owner cleanup. Actual playback/GPU still requires a real-device test separately.

Exact relative evidence identities in EVIDENCE-MANIFEST.md. Full phase and unchanged repeat reports retain all controls.
