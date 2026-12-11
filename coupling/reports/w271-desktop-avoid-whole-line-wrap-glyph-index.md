# Desktop: avoid retaining a per-glyph index for source-ordered line wrapping

Base: Proteus-desktop 3ece093f8c7988ba462f676e0d67e3c3802539f2. Dot campaign tip inspected: 19fcb750eb4ca9816656f654c212498379a4a964. Patch SHA-256: 14350422ba5db08272de8b4a107e8f436ab24630e392be64bf976ab21c79944d.

The native window's LineLayoutCache owns WrapScratch beyond individual views. Before, even a simple line inserted each shaped glyph's source offset into a hash set before looking for legal wraps. Its backing table stayed allocated when layout/source buffers and their chat had gone away. Now the renderer uses each run's existing order metadata plus its first/last offsets. When runs collectively follow logical order, it intersects monotonically increasing break offsets and actual glyph offsets directly. No hash table for such a line. Empty/multiple runs, repeated cluster offsets and ligatures are allowed. Reordered runs/RTL use the original hash path; capacity already allocated by a large reordered line is not reclaimed. No user state, tab policy, normal frame cache, recent shapes cache, or ICU segmentation changes.

### Synthetic native witness, not full Desktop PSS

Shaped each source using actual CPU HarfBuzz + DejaVu Sans Mono. The extracted GPUI wrap function used native ICU 76 line breaks in UTF-8 space, with the same break producer on both sides (production uses ICU4X). The test substituted its equivalent consecutive-index iterator filter for itertools dedup; rustc_hash 2.1.2 and smallvec 1.15.1 real. After dropping the large line and document, wrapped a small status line with the same window-owned scratch. These are *single rendered lines*, not chat/message counts. Live bytes are Rust allocator-requested bytes released by dropping just that scratch.

| Source | Retained scratch before → after |
|---|---:|
| 416 glyphs, spaced Latin | 5,136 → 512 B |
| 53,248 glyphs, spaced Latin | 655,376 → 65,536 B |
| 1,048,576 glyphs, no spaces | 18,874,416 → 32 B |
| 1,048,580 glyphs, spaced Latin | 20,971,536 → 2,097,152 B |
| 32,768 glyphs, Hebrew RTL control | 655,376 → 655,376 B |

Eight alternating isolated A/B process pairs (each runs five wraps of the already-shaped line; median of per-process medians, not cold-shape or re-open latency): spaced 416 glyphs 12→11 µs, 53,248 1,118→838 µs, 1,048,580 35,662→19,612 µs. Individual timings noisy; no frame-rate claim. Synthetic process PSS delta after returning to small line vs pre-large baseline: largest no-spaces 36,865→241 KiB in these runs; allocator/system reuse means this is **not** an expected Desktop RAM reduction. A workload that only opens many short lines should not expect the large-line savings.

Focused native tests: 3/3 original, 4/4 with added test for across-run ordering, unchanged relative source boundaries and hash table admission. A/B 22,400 input combinations across widths/clamps/duplicate, ligature-like missing, reversed, randomly reordered and empty runs, mixed ASCII/CJK/Hebrew/newlines; exact matrix digest 14403595297858224803. Byte-for-byte patch application to pinned source and rustfmt --check passed. No full GPUI build, GPU run, real profile, or live tab-switch test. Separate from the recent shaped-layout admission patch; no savings addition without end-to-end data.

Repro: Apply ready.patch to the pinned Desktop source. The native regression is wrap_scratch_indexes_only_reordered_glyphs. Local isolated evidence: verify.py, fixture.rs, font.rs, probe.rs, validation.txt and rewrap-control.txt, in the lane directory. verify.py expects the pinned before/after source at base/vendor/gpui-fast/src/text_system/line_layout.rs and new/vendor/gpui-fast/src/text_system/line_layout.rs, the shared local rustup/Cargo cache, libharfbuzz.so.0, libicuuc.so.76 and DejaVuSansMono.ttf.
