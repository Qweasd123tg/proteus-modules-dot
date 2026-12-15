# ARCH166 Core: write quoted Mermaid node labels directly

Remove two materialization layers from the diagnostic renderer. Config and
slot nodes no longer concatenate label pieces into a temporary string.
Config, slot and tool nodes use the same borrowed formatter, which writes
ordinary runs and entities directly into the final graph instead of building
an escaped copy. No node grammar, graph edge grammar, permissions, profile
selection, tool filtering, IDs, ordering or return value changes. In
particular, when any piece contains a quote, hash or ampersand, colons in
**all** pieces are encoded; colon-only labels keep literal colons. Mermaid
edge labels and the separate runtime graph retain their existing escaping.
One production file, +34/-26 lines. No test files added to Core.

## Exact git compatibility

Stock Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, Dot
`53c69ee386c3ced9b27c2e58fbd845704d191d39` (Core changes through #0779).
One forward patch works on clean stock or atop the compatible series. If
using #0470, apply it first: that older diff anchors on the original label
call sites. The narrow tool-label hunk deliberately anchors only on the
unchanged classification after the label, independent of #0470's node ID.
The unsupported order was checked on an isolated index and left no changes.

- Stock: `7e4105b1da86c30c3c30a412655f1aa1198f7faf` →
  `8039d47e24da7af6c55f83b81594b7295750b73b`.
- Compatible 61-change stack: `d5aa5d6b2094ee98004f813b76ea51618bf49e44` →
  `92cf7919ea8f8782004c5a10e4f3248cb4a72cd9`.
- Verify 25 exact forward/reverse cases including #0470 alone, intermediate
  series, and the optional hook/profile/catalog fixes. No #0631.
  `verify.py` pins the existing patch inputs to exact Dot Git bytes and
  verifies the native source extracts and modes. It operates only on an
  alternate Git index. `trees.log` contains every tree.

## Native proof

Rust 1.100.1, `rustfmt --check`, actual Mer-maid renderer and helper source
from the four product trees, fixture topology DTOs. `run.sh` builds only
these source files and the standalone test. Two orders across the four
variants: 3/3 existing renderer tests each; 16,302 direct labels, 2,184
varied graphs (including duplicate edges) and 48 extra large-label graphs
per variant. Direct cases span single/paired/tripled parts, triggers in
another part, punctuation, Unicode, control characters and long runs.
The independent joined-label oracle checked every node label. Frames
including every result's length and bytes had identical pinned SHA-256:

`c1c8b1ea488d5c0a3d7e827e2e0deca725234d0830533ca5e6e5c0aacdc681ed`.

The mutated formatter which searches only the first part was rejected on
`["left:", "<br/>", "right#"]`. Negative witness and per-variant receipts
are included. Reproduce with `python3 -B verify.py`, then
`./run.sh stock stack-chosen chosen stack-stock` and
`./run.sh stack-stock chosen stack-chosen stock negative` using the existing
pinned workspace inputs.

## Allocation scope

On the current stack for the 2,184 ordinary synthetic graphs the aggregate
allocator calls fell 196,545 → 91,021 and requested bytes 36,861,094 →
32,340,925. The sum of returned String capacities stayed 9,454,240 bytes.
Across the 48 large graphs calls fell 988 → 655 and requested bytes
27,637,555 → 13,908,051; returned capacity sum 7,150,086 → 7,135,888.
Direct labels used an already-sized output buffer, in which the old
temporary strings made 42,128 requests and the new formatter made none.
Requested bytes sum alloc/realloc size arguments across cases: not peak or
retained RAM, and not a performance claim for the whole application.
Raw `*.alloc` receipts and `allocation-summary.json` separate stock and
stack. No full Cargo / CLI process / HTTP, parser GUI, provider or workload
benchmark run here; native scope is the real renderer with fixture inputs.
