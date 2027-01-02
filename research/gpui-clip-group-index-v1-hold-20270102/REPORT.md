# GPUI rounded clip group index V1 — negative result

**HOLD, reject V1. No product patch included.** Large sibling groups improve strongly, but ordinary small paths consistently regress and extra temporary memory grows. Not counted toward architecture target.

Source Desktop base `413174aefabab1876ab9712aee37a784cf59a40e`, AGENTS `2ba36ac814f65b3e47ccbbf346c3a64173addcc7`, path `vendor/gpui-fast-wgpu/src/fast/frame.rs`, baseline identity `38742 e34969c14e5a1076739ba110421ffb31c5d980bd72bfbc3a01e2ca959e5ae602 c2f1fccfc1a1161ce35b7515de79f921051c16fc`; investigated candidate `3552 7efef9f341e5fd942ff07164ac21a948310e0045d87ac896821a5432e2cf6c7b 12864e17d834183d5c3a81bac6984abf4bfe05bb`, exact strict four hunks and reverse verified, compatible with #3279 at source. No application changes. 

Hypothesis: replace repeated linear matching of reserved group frames with a lazy index on the second eligible candidate, and binary-search group plans. First matching ordinal retained for duplicates, tile_size0 filter and reserved threshold/kind semantics preserved. For S distinct sibling group frames and exactly S corresponding one-sprite batches, chosen ordering has each searched frame/key ordinal once. Old plan and collect each scan layers (2×S(S+1)/2) and collect scans GroupPlan (1×S(S+1)/2), total3×S(S+1)/2: 1000=1501500; 5000=37507500 (theoretical bound, provenance not visibility). Candidate first lookup at most S then one frame traversal S, sorted index and group plans O(S log S), two binary lookups per later group O(log S); additional ephemeral tuples up to 16S logicalB (actual capacity may exceed and stack per recursion); no reduction claim for composite pass/layer traversal, native CPU/FPS or whole app. SmallVec inline capacity eight no heap for small groups but frame stack footprint larger; measure ordinary no/one/two groups, actual machine output.

## Exact projected A/B measurements

Actual AtlasTextureId/Kind/LayerKey/GroupPlan, exact lookup/plan paths with explicit projected Scene/LayerFrame/trace rather than full native GPU layout. 27 deterministic parity cases including duplicates, first match, recursive/reentry, 8/9 spill and missed reserved keys. Independent exact list/parity on all4 optimized binaries, actual old scans and new sort/lower-bound preserved in machine code; B stack frame reservation grows by 480 B per recursive call in this projected ELF (0x38→0x218). Not a native stack or FPS claim. Cold is primary (fresh plan), warm reuses outer projected buffers only, not native product's fresh plan. System/Counting separate, balanced 9 triplets each mode, 729+729 timing and 216+216 allocation snapshots (1890 total). Independent raw review exact all IDs, protocol, CPU5/runner4, parity and owner lifetime/drop; count observed live affinity202/216 cold,206/216 warm, otherwise taskset requested only.

| Scenario | Cold CPU µs A→B (paired Δ, wins) | Warm CPU µs A→B (paired Δ, wins) | Cold requested extra peak B; requests | Warm requested extra peak B; requests |
|---|---:|---:|---:|---:|
| boundary | 0.124→0.179 (+34.48%, 1/9) | 0.062→0.100 (+48.89%, 0/9) | 448→448; 4→4 | 64→64; 1→1 |
| duplicate-break | 0.084→0.114 (+34.98%, 0/9) | 0.057→0.083 (+46.76%, 0/9) | 320→320; 3→3 | 64→64; 1→1 |
| duplicate-key | 0.084→0.110 (+31.68%, 0/9) | 0.055→0.085 (+55.56%, 0/9) | 320→320; 3→3 | 64→64; 1→1 |
| duplicate-kind | 0.137→0.179 (+31.42%, 1/9) | 0.073→0.107 (+48.14%, 0/9) | 448→448; 4→4 | 64→64; 1→1 |
| duplicate-separated | 0.134→0.181 (+37.64%, 0/9) | 0.073→0.113 (+50.47%, 0/9) | 448→448; 4→4 | 64→64; 1→1 |
| flat-atlas-layers | 0.183→0.176 (-3.16%, 5/9) | 0.055→0.052 (-5.26%, 8/9) | 640→640; 4→4 | 0→0; 0→0 |
| flat-atlas16 | 0.322→0.335 (-4.44%, 5/9) | 0.047→0.051 (+6.84%, 0/9) | 640→640; 4→4 | 0→0; 0→0 |
| flat-empty | 0.024→0.024 (+1.97%, 4/9) | 0.009→0.009 (+4.58%, 3/9) | 128→128; 1→1 | 0→0; 0→0 |
| hit-then-miss-many-layers | 5.112→3.827 (-25.86%, 9/9) | 5.129→3.826 (-26.09%, 9/9) | 320→320; 3→3 | 64→64; 1→1 |
| miss-one | 0.041→0.043 (+6.81%, 0/9) | 0.014→0.017 (+20.14%, 2/9) | 256→256; 2→2 | 0→0; 0→0 |
| miss-then-hit-many-layers | 5.141→3.783 (-26.48%, 9/9) | 5.132→3.752 (-27.72%, 9/9) | 320→320; 3→3 | 64→64; 1→1 |
| miss-two | 0.043→0.060 (+38.60%, 0/9) | 0.016→0.033 (+112.06%, 0/9) | 256→256; 2→2 | 0→0; 0→0 |
| miss-two-many-layers | 5.190→3.943 (-24.59%, 8/9) | 5.164→3.816 (-27.81%, 9/9) | 256→256; 2→2 | 0→0; 0→0 |
| nested-reentry | 3.063→3.673 (+12.28%, 2/9) | 2.717→3.377 (+27.54%, 0/9) | 13504→13504; 24→28 | 1216→1728; 11→15 |
| root-one | 0.069→0.075 (+7.46%, 3/9) | 0.042→0.046 (+10.00%, 1/9) | 320→320; 3→3 | 64→64; 1→1 |
| root-one-late | 0.721→0.390 (-43.64%, 9/9) | 0.681→0.362 (-47.76%, 9/9) | 320→320; 3→3 | 64→64; 1→1 |
| root-two | 0.085→0.116 (+34.83%, 1/9) | 0.058→0.090 (+54.70%, 0/9) | 320→320; 3→3 | 64→64; 1→1 |
| root-two-late | 1.402→1.035 (-28.08%, 8/9) | 1.391→0.955 (-31.35%, 9/9) | 320→320; 3→3 | 64→64; 1→1 |
| root-two-reverse | 0.085→0.121 (+39.62%, 0/9) | 0.058→0.089 (+50.69%, 0/9) | 320→320; 3→3 | 64→64; 1→1 |
| siblings100 | 8.072→5.219 (-36.93%, 9/9) | 7.427→4.226 (-42.64%, 9/9) | 14336→14336; 19→23 | 2048→4096; 6→10 |
| siblings100-reverse | 9.140→4.974 (-44.84%, 9/9) | 8.492→4.379 (-48.84%, 9/9) | 14336→14336; 19→23 | 2048→4096; 6→10 |
| siblings1000 | 524.642→68.837 (-87.11%, 9/9) | 519.796→49.537 (-90.50%, 9/9) | 114688→114688; 28→35 | 16384→32768; 9→16 |
| siblings1000-mixed | 1142.780→73.143 (-93.66%, 9/9) | 1162.716→53.186 (-95.51%, 9/9) | 114688→114688; 28→35 | 16384→32768; 9→16 |
| siblings1000-reverse | 526.132→70.753 (-86.46%, 9/9) | 523.740→55.153 (-89.90%, 9/9) | 114688→114688; 28→35 | 16384→32768; 9→16 |
| siblings32 | 1.454→1.609 (+10.50%, 1/9) | 1.071→1.339 (+22.73%, 1/9) | 4608→4608; 14→16 | 512→1024; 4→6 |
| siblings8 | 0.429→0.541 (+23.14%, 1/9) | 0.214→0.306 (+33.35%, 2/9) | 1152→1152; 8→8 | 128→128; 2→2 |
| siblings9 | 0.518→0.667 (+28.64%, 0/9) | 0.280→0.416 (+51.56%, 0/9) | 1792→1792; 10→11 | 256→512; 3→4 |


All large gains cannot offset known repeatable ordinary regression without evidence of real stock distribution. Cold root-two-reverse +39.62%, miss-two +38.60%, duplicate-key +31.68%, siblings9 +28.64%, all9 slower; warm root-two +54.70%, miss-two +112.06%, duplicate-key +55.56%, flat atlas16 +6.84% and nested reentry +27.54% all9 slower. Many ordinary B exceed both A controls on all9, A/A typical3–10%. No retained memory reduction; cold peak equal across all cases. Warm1000 extra projected peak16→32KiB, req9→16, cumulative32704→65216B; retained output114688B unchanged. Cold1000 req28→35, requested229056→261568B although peak114688 preserved. This is measured allocator requested memory, not PSS. No benefit claimed for actual whole rendering.

## Provenance and failure

Optimized System A4554360B SHA7e0a84a71aa2777b195f6167726edcefd639bbe467d3d6e655105d5d9f97796d, B4573704B SHA83c41f5db8d5bd72fe9e1956435afaf19dfa27257086fd35271af05d145ecde9; Counting A4537896B SHAab35ab395316667c5e932cfcff01dd3eacfc0046bbab637b94fc87a2486e5982 B4557592B SHA1492b73afb8ad0135f866e516e1f926c99ae619ab69445ed6d1c81b3e58b9220. Pinned SmallVec1.16.3 exact local archive and Rlib f694c12dd10f729bbabb8086f0d90303efd2f5f5800471d532a60175aaf694c4. All four list SHA d5c0c030e000fad1c6f8dbaaabc0ff3dd5b3bf280b39e285c70b4a9993a55501 and parity SHA758bc5b48d59512550f6f2d80ed0cf8c7609109f02b0ae51db6ba7f2abf3d0b3; zero stderr. Original count harness failed parsing first valid COUNT because of doubled regex escaping; failure preserved raw0. Independent count-only V1.1 corrected both bracket parsers, kept exact binaries and frozen43-file manifest661370290f50836789c406738ca34159c1807f787e9d58577fc87f3eef94c1bb; no timing rerun. Original runner SHA15ff05da5882f99becc6131aa9def5d6d3516f5970621de6f72b0a6d6ea865ce, corrected SHAe431f8e91fd83ee3f0c96a80b93384f57dc68c035f474ea1ac1e1dc8a2f2b1ad. All successful mode runs rc0/stderr0; raw cold timing973498B f9d4ca32bb43f5fc461092d8191651f8f790627e85999f3e3c68ca65a8d71960, warm971807B3996d8232f51f53b016510bfb02200b0a4600e0e3bca3c4d5564ce6aed18812c; count cold306178B5d87614d9edc56b25dc56f920212db20833b45b71354bc6fadb4e4b66c8dc9c6, warm304518B927d88e8f9002161ffb3e50c2d6c52641d6e711b31fd8cd59ae93150d8ca4f1d.

## Decision

Do not ship V1 or increase accepted patch count. New design only if stock large groups are shown frequent and ordinary path can be structurally preserved; no post-hoc threshold tuned to these rows. Native pixels/GPU/app memory/full FPS untested; no pins/Forge/app branches changed. Preserve negative results, move to other candidates.