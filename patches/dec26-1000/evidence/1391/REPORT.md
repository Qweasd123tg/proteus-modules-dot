# TUI keymap media existence: remove gallery materialization (source GO, native pending)

Base ce0fb189766649bf7780018b6e11c98e517b1fb9, exact cumulative current preimages. Files model.rs 2d6b9e8b118389728ccbf62531b3e6c28bb64853→79876e2d7ee21a54ff4c1abb3de3604414a65b34; scan.rs 388b71e3c33daa1a8ee66d685dd89ff5dd3e630a→f9ccaea1af6c3b27cf0762cbacaed49da9967e43; tests/all/media.rs 44a0509a9b713c4632f2ad44feee142fc6d009cb→368db60b8ee613d73285fd636fc0ed1aaf04b4b7. Candidate SHA256 c1612501583f240d225a063e734ead3af862a800b3a7cfde9766d73c780f5490, patch-id 7362f77008017c0fd81ba8a8c070a93e8585af3b. Exact cumulative git apply --check passed. No shared edits/publication; no Core/IPC/vendor/pin changes.

## Actual producer and minimum

session.media.view command availability calls media::has_media on key handling; only when rich media enabled and existing revision/found-count cache misses. Existing scan::has_media calls window(...,1), which constructs Vec<MediaItem>, clones/builds inline URIs for all media in first admitted group, then discards the entire gallery just to check nonempty. With staged revert it also constructs held groups even when hidden. Minimum existence requires checking admission and visible suffix, not allocating URI bodies or constructing item IDs. Full gallery/window, scan groups, archive, unchecked/check_loaded and video projection fallback unchanged.

## Equivalence

- User: visible_files gallery retains every nonimage and deduplicates only images with exact MIME/name/description/mention/data; admission depends only MIME/name. If any raw attachment is admitted, the first duplicate representative is admitted; dedup cannot change existence. Existing media_kind handles case and generic extension; no new URI validity claim.
- Tool: unchanged tool_display_content (including Unknown fallback JSON) and display_tool_file (data placeholder/hash rules), same media_kind with nullable name. Short-circuit before allocating URI/item. Synthetic uses existing generated helper, other types false.
- Assistant reply when no admitted tool media uses same old reply_media and found callback. If tool establishes existence, skip video projection; checks::found is a read-only lookup, no file check/action. Full gallery still visits everything as before; no change to order, IDs, media bytes, checks or viewer.
- window_any visits same newest-first hidden-filtered rows. No staged boundary: any admitted row. Boundary found: ignore it and all more recent rows; only older rows can show. Repeated ID uses first visible match as Revert.feed. Boundary absent: old held groups visible only at complete EOF; partial window false. Exact hidden filter uses pending state and staged flag, existing no more/newer conditions. No cache or persistent memory added.

## Measured source phase (not full application)

CPU8 optimized rustc1.100.1, 7 adjacent old/new/old processes each fixture. Exact extracted user/tool projection/admission, media_kind, attachment URI and path functions, Revert and window_any. Fixture uses structurally faithful minimal message/attachment/tool types, completed tool borrowed content; no native payload, generated/archived stub excluded in phase timing, actual native test covers those types. Raw bench.txt.

| Fixture | Wall old→new | VmHWM KiB old→new |
|---|---:|---:|
| one 128B user file | 1001.5→93ns | 1132→1132 |
| one 128B completed tool file |721→61ns|1134→1132|
| 12 rows with one 64B nonmedia file |1004.5→689ns|1140→1136|
| one user message 4×4MiB inline |15.074ms→155ns|42030→17536|
| completed tool 4×4MiB inline |11.665ms→256ns|42034→25712|
| staged hidden rows 4×1MiB each |6.282ms→278ns|23648→13472|
| missing boundary partial 2×(4×1MiB) |6.351ms→92ns|19532→9356|

Large synthetic stress, not typical message distribution. Initial source owners are present in both runs. Peak reductions ~23.92/15.94/9.94/9.94MiB respectively in specific old materialization phase. Measured new tiny times include no URI materialization, not a claim of whole keymap/app/network/FPS latency. CPU tick old large 6–12 ticks across 8–10 reps vs new below timer resolution; no zero-CPU claim. Ordinary no-media median −31%, no material regression. All checksums match.

## Native gate

Source-extracted parity exhaustive 12,288 combinations of first/last/duplicate boundary/hidden/media/user+tool mixed/complete vs partial (1/1, unit.txt). Native unit fixtures actual generated user files with duplicates/generic MIME/case, rejected MIME despite name, assistant completed/error/unknown with placeholders/invalid scheme/generic MIME, system and existing synthetic local/remote admission parity; window exhaustive hidden/staged/duplicate/complete. Added actual headless app integration media_keymap_existence_matches_gallery_across_staged_revert (loaded image duplicate, nonmedia older row, actual store staged/cleared events, compares public gallery and keymap flag). Native not run by subagent. Root serial commands: CARGO_BUILD_JOBS=1 cargo test -p opencode-tui --lib media:: ; CARGO_BUILD_JOBS=1 cargo test -p opencode-tui --test all media::media_keymap_existence_matches_gallery_across_staged_revert ; existing media suite as appropriate. No additional optimization of unchecked because not needed for independent proof and would broaden path.
