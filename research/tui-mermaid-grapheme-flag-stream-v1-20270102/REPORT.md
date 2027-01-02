# Stream regional-indicator recognition in Mermaid grapheme width

Status: **isolated phase GO / native HOLD**, not accepted in architecture count.

- Repository Proteus-harness/Proteus-tui, base `27ce6da4fce8441bf6b4a56fea8926b9773da2f7`, AGENTS blob `e70a46b3e8907b472a6594868efb447192146d12`.
- File `packages/cli-rs/crates/mermaid/src/core/text.rs`; baseline blob `637891f4838cf29da42878106d72819bad1e53b6`.
- 1142 B independent candidate, SHA-256 `5cad57d637152d634130ab4dbbd6a40c11607743e231a387ab33592fb8427c13`. Strict forward and reverse exact; applicable unchanged after #3265 and #3267, independently validated. No prerequisite; no additive performance claim.
- Safe Rust, private implementation only. Only private flag(grapheme) in text.rs, replaces Vec<Option<char>> and adjacent windows with stack Option<char> previous and bool found. Original letter closure exact unchanged, same FLAGS byte table/chunks(2), same ordered pair check and intervening None breaks. No new Unicode/emoji/width rule, no fast-path change; width ASCII check and prior ignored/default-ignorable/wide/keycap/rest.emoji short-circuit byte identical. Existing public grapheme_width and width signatures unchanged. Safe Rust, no security/authority/tool/network/IPC.

## Why
For a mixed printable string e.g. 1024 ASCII letters plus one Cyrillic narrow character, width whole-string ASCII guard fails and all1025 individual narrow graphemes reach flag; so source creates up to1025 temporary Vec owners, each single Option<char> logical 4B before unknown capacity/compiler effects. Same in actual Canvas.text_with mixed path; clipping does not skip width computation. Pure printable ASCII width and Canvas paths bypass flag and should remain unchanged. All-wide/emoji bypass; mixed ASCII+Cyrillic, Latin accented/combining or narrow Unicode labels are ordinary legal workloads, 1024 chars below actual label cap. Large graph labels repeated across route geometry and drawing multiply churn, but no measured frequency, allocation bytes, runtime, native Canvas or PSS claim yet. Candidate makes query stack-only; not optimizing Unicode segmentation itself or existing graph buffers.

Original chars().map(letter).collect() evaluates letter for all chars in order, then pair windows until first match. New loop evaluates every letter in identical order; previous stores last mapped Option (including None, not last Some), found only set by first identical pair match, no further flags table checks after found but continues mapping to preserve eager behavior including debug overflow in unchanged `(wrapping_sub + b'A')`. A direct invalid char in range U+1F1A5..U+1F1E5 can overflow debug mapping; a legal flag pair followed by one such char must still panic just as original rather than returning early. Mapping is pure and table is fixed/read-only; interleaving scans before remaining mappings has no externally observable side effect except removed heap work. Empty/single/two/long grapheme, repeated pair, intervening nonregional chars, first true then trailing chars preserve exact Boolean. In release original arithmetic wrapping behavior unchanged; do not fix independently. No direct panic equivalence claim yet: fixture source plan includes catch_unwind in debug with same normal/panic disposition, and exact release parity. Existing direct grapheme_width tests cover controls, ignorables, Hangul filler, regional flag accepted/reversed, emoji/keycap/combining. Real compiler may eliminate original Vec for some inputs; validate actual optimized measured function retains allocation and B no temporary allocation before accepting.

Actual call reach: 
- text: width lines11–16 guard whole printable ASCII; nonASCII grapheme iterator calls grapheme_width, lines21–32 actual guard chain. Only flag private caller grapheme_width line32.
- canvas: core/canvas.rs blob0947417a58a5442dc8f06d485fc056bc6dc7480d lines109–135 text_with has unchanged printable ASCII fast path; nonASCII/mixed invokes text::graphemes and grapheme_width at122, max(1), including letters outside visible clipping (width computed before clipping). row dimensions width call line161. Actual canvas has max250,000 cells; not modifying any clipping or quality.
- sequence: sequence/placement.rs blobe4388d1b094b7a5af14a6c74b453d9dfc24aa0fa lines114–152 label/note/header/message/self loop widths, step_content/group bounds and participant centers repeatedly call width; actual drawing uses width then Canvas.text.
- flowchart: flowchart/drawing.rs bloba0d72ad89321aa3cd5000fcabe50a6f67124085a lines77/132 width run offset and label centering, routing.rs title_bounds line68–83 padded widths. Native calls unchanged.
- timeline: timeline.rs blobf994beaffaca4f0578f343a031e24ce5ccbb2525 lines151/159/160/169 width measurement, rows177/196/214 centering. state/drawing.rs blob28b6e553afe830645390094eb7723746d1bff6e7 lines148/234 label widths.

## Isolated exact pinned A/B

Actual core/text, entities, wide and Canvas, with baseline and candidate in separate namespaces, pinned regex 1.13.1 graph and unicode-segmentation 1.13.3, Rust 1.100.1 optimized host binaries. Real scalar width/grapheme/flag timing, not whole Canvas rendering. Independent peer confirmed actual machine code A retains Vec<Option<char>> allocations/reallocations and deallocates; B register-only flag routine with no allocator/calls, still mapping after match. Timing System allocator and Counting separate. CPU child5, runner4, balanced AAB/ABA/BAA 9 triplets/case; 648 timing records, 192 counting records. 24 cases; count 4 observations per arm, exact repeat. Prepared inputs and parity outside measured section. Timing CPU live before/after on CPU5; Counting confirmed live affinity in 3/192, other189 taskset requested only. All held/after = baseline; candidate B 96/96 snapshots zero requested allocation. No anonymous RSS/PSS inferred.

| Scenario | Pooled CPU µs A→B | Paired CPU median Δ | Pairs faster | A/A median spread | Pooled Rust wall µs A→B | Allocation requests A→B | Cum requested B A→B | Extra requested peak B A→B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ascii1024 | 0.620 → 0.472 | -24.06% | 7/9 | 2.11% | 0.607 → 0.460 | 0 → 0 | 0 → 0 | 0 → 0 |
| ascii_short | 0.009 → 0.009 | -11.84% | 8/9 | 10.94% | 0.008 → 0.007 | 0 → 0 | 0 → 0 | 0 → 0 |
| combining256 | 19.965 → 15.487 | -23.46% | 9/9 | 4.95% | 19.767 → 15.363 | 256 → 0 | 4096 → 0 | 16 → 0 |
| cyrillic1024 | 86.034 → 75.128 | -13.69% | 9/9 | 2.46% | 85.744 → 74.786 | 1024 → 0 | 16384 → 0 | 16 → 0 |
| direct_ascii | 0.041 → 0.026 | -43.00% | 9/9 | 11.69% | 0.038 → 0.023 | 1 → 0 | 16 → 0 | 16 → 0 |
| direct_combining | 0.050 → 0.034 | -31.75% | 9/9 | 10.53% | 0.047 → 0.031 | 1 → 0 | 16 → 0 | 16 → 0 |
| direct_existing | 1.128 → 1.006 | -9.61% | 9/9 | 7.82% | 1.100 → 0.985 | 7 → 0 | 112 → 0 | 16 → 0 |
| direct_flag_empty | 0.042 → 0.018 | -60.08% | 9/9 | 9.22% | 0.038 → 0.011 | 2 → 0 | 32 → 0 | 16 → 0 |
| direct_flag_long_early | 1.493 → 1.402 | -4.06% | 7/9 | 7.32% | 1.402 → 1.334 | 3 → 0 | 7224 → 0 | 4128 → 0 |
| direct_flag_long_late | 1.956 → 1.367 | -29.94% | 9/9 | 3.58% | 1.872 → 1.281 | 3 → 0 | 7252 → 0 | 4144 → 0 |
| direct_flag_pairs | 187.600 → 177.715 | -6.36% | 8/9 | 3.08% | 186.640 → 177.090 | 676 → 0 | 10816 → 0 | 16 → 0 |
| direct_flag_separators | 1.138 → 1.106 | -2.67% | 5/9 | 8.74% | 1.099 → 1.074 | 8 → 0 | 128 → 0 | 16 → 0 |
| emoji256 | 17.501 → 18.152 | 2.08% | 1/9 | 3.82% | 17.337 → 17.978 | 0 → 0 | 0 → 0 | 0 → 0 |
| empty | 0.007 → 0.006 | -5.53% | 7/9 | 12.92% | 0.005 → 0.005 | 0 → 0 | 0 → 0 | 0 → 0 |
| flag256 | 46.241 → 43.598 | -4.82% | 9/9 | 2.44% | 45.936 → 43.712 | 256 → 0 | 4096 → 0 | 16 → 0 |
| ignorable | 0.106 → 0.104 | -0.52% | 5/9 | 8.45% | 0.101 → 0.100 | 0 → 0 | 0 → 0 | 0 → 0 |
| keycap256 | 12.350 → 12.401 | 0.46% | 4/9 | 2.38% | 12.238 → 12.259 | 0 → 0 | 0 → 0 | 0 → 0 |
| mixed1024 | 52.780 → 37.336 | -28.08% | 9/9 | 2.49% | 52.449 → 37.095 | 1025 → 0 | 16400 → 0 | 16 → 0 |
| mixed256 | 13.496 → 9.693 | -29.33% | 9/9 | 3.62% | 13.429 → 9.607 | 257 → 0 | 4112 → 0 | 16 → 0 |
| mixed32 | 1.758 → 1.286 | -27.07% | 9/9 | 5.29% | 1.739 → 1.265 | 33 → 0 | 528 → 0 | 16 → 0 |
| mixed_control | 0.205 → 0.164 | -23.20% | 9/9 | 5.76% | 0.200 → 0.159 | 3 → 0 | 48 → 0 | 16 → 0 |
| mixed_short | 0.250 → 0.201 | -23.09% | 8/9 | 4.89% | 0.244 → 0.195 | 4 → 0 | 64 → 0 | 16 → 0 |
| narrow_short | 0.101 → 0.082 | -15.04% | 9/9 | 6.59% | 0.099 → 0.079 | 1 → 0 | 16 → 0 | 16 → 0 |
| wide256 | 17.904 → 17.654 | -2.32% | 5/9 | 3.85% | 17.726 → 17.204 | 0 → 0 | 0 → 0 | 0 → 0 |

Paired percentages computed from each triplet, not necessarily ratio of pooled medians. Ordinary gate was median >5% adverse and all9 slower; none of16 ordinary crossed it for CPU, Rust or parent wall. Directional costs remain: emoji256 +2.08% paired CPU, 8/9 slower, A/A spread3.82%, 5/9 B above both As; Rust wall +2.40%, 8/9 slower. keycap +0.46% CPU 5/9 losses. Wide CPU −2.32% but worst +23.08%. Direct long-early worst +51.89% CPU, 2/9 slower; long late 9/9 wins. Pure ASCII1024 apparent −24.06% is not attributable to flag change (same guard, zero allocation both), noisy worst +158.07%; do not claim gain there. Native gate must resolve ordinary rendering frequency and controls.

## Equivalence and provenance
All24 exact scalar proof rows, all676 regional pairs (259 accepted), existing 16 direct grapheme controls, 2432 actual projected Canvas cells/styles/attrs/runs (checksum9979), release 260 overflow placements 130 true/no panic; debug all260 each arm panic exactly as baseline with hook restored. All3 proof outputs1195B; release SHA adfd83ab07d6e3c183459297cd48cd732237cd5e0caab0bc9c7ad8a326e74941, debug c38173bbefde5bcabcbd13a0843c918eb261812f27572330b00849b577d5283a, stderr0. Do not change existing debug overflow semantics in this candidate.

Exact ELF System608248 B SHA 3dba312b16c5f049d5f340d24635dde2296a7a73b7c18cd05de53dd76167ae0f; Counting602384 B SHA 80cf5bf4e6b14980b3bc8eccf5d139f3ff10984e6ee53e5d6baa5253f2f98160; debug16924528 B SHA bd11d130f11b857bfe9a94b2c74a84c34e3b8a4865bc3749bce00f03adec6430. Runner V1.1 SHA ce4b53d1ec211a8f89b036cedc7ad1da63c11a631ac7de93082e61181b54a02a, frozen 40-file manifest SHA ec89636fe6a691b17207f4590cd1dd03db749ca6f4687bdfe66b383e33a33679; timing raw641586 B SHA db73118dbfc5de2dbb7184214352998c0c08a27f6ad8a5a4516f8940a2d48aaf, count raw185398 B SHA 43f4192b075b62c3607e5713651488eb82c7d9e3255091603f8c31e9bc348c5a. Independent raw reviewer recalculated all840 records and exact stats, no child dirs left. Timing complete SHA f31609425ba3a864f9d08dca132b4459920dadd10e17fbbfb0b35db3f0ab0e28; Counting complete SHA 2f80f1ffc194ba699456da7409bf3af2ca9e1cf300aad442c0681058d43b263c.

## Remaining gate
Full pinned native TUI dependency graph unavailable on this stand. Do not substitute versions or treat the projected Canvas parity/CPU phase as native. Verify full locked native Mermaid package and stock flowchart/sequence/timeline/state output, actual app/frame profiling and usual UI controls before acceptance. No app main/pins/Forge changes, no FPS/whole-app RAM claim. DOT count unchanged.
