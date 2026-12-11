# Desktop: do not build a discarded caption for the lane-diagram cell

Desktop `5ca9b96b2cd65e94bed5ccda3d6b9f12a5913448`; Dot inventory `862344b694c50682dec6954f85b9a9b17c5cdabd`. No prerequisites; also verified on top of #0974. SHA-256: `6fc7708071639d38c35073e017ecd9ac13ac7f75c601b4ca8a94304f5e65cf86`.

In the native Lanes list (e.g. a commit history), the graph column draws lane tracks and reference chips, not the row's ordinary cell text. The renderer used to copy the text, build two GPUI containers and a caption, then discard this subtree before painting the graph. It now chooses the visual before constructing content. Text, person and monospace cells keep their original rendering; the monospace font is requested only in the monospace path. No changes to schema, selection, focus, tooltips, column sizing or event handling.

`python3 proteus-rust/w236-desktop/verify.py` compiled exact row composition, slot widths, diagram/refs composition, person avatar, and caption constructor with inert GPUI primitives on Rust 1.95. A/B: **3,024** matching retained tree/style signatures (order, visibility, weights, four column types, refs, focus, selection, Unicode text, tooltips); same after #0974. Apply/reverse/whitespace/rustfmt checks passed.

For 1,024 synthetic row draws with one graph and one text column, constructed cell captions fell **2,048→1,024**, including with the ordinary empty graph string. In that normal case the byte count of text given to captions stayed at 1,024. With a deliberately nonempty, ignored 1 KiB placeholder in each graph cell, the same count was 1,049,600→1,024 bytes. This is 1,024 individual draw calls, not a claim that a virtualized viewport paints 1,024 rows at once. No live frame, allocator, PSS, or whole-app FPS measurement.
