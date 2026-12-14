# One traversal for declarative widgets

[Patch](../../ready/0246-desktop-share-widget-tree-traversal.patch).

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. Production +32/−61 (−29).

Visitors and validation share a pre-order walk of ten widget container shapes. Per-node validation runs before descending and still stops on the first error. Keeps depth and total node limits, Sortable item accounting, and stored child order, including tab and item children. The widget protocol and renderers are unchanged.

Exact source round-trip, 17/17 hunks, Git blob `2dc9f415` → `67ab767b`. Focused native Rust 1.100.1: 43 existing schema tests plus one synthetic matrix per side. Compared 1,260 trees (963 rejected), 13,196 early-stop positions and 1,800 incoming envelopes, including ContentError versus a general error. Trace bytes identical. Small test icon inventory, no full Desktop build, GPUI run, or latency measurement.
