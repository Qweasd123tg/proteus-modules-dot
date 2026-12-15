# ARCH202 · Desktop #0995 · One tree walk for pane lookup and empty-window policy

When the last tab disappears, the window still needs a pane for the next
chat or document. The placeholder rule used to reimplement the pane-tree
recursion in the operations layer. It now consumes the same short-circuit
walk as tab lookup, focus and validation. The tree owns traversal and the
immediate child's optional size; the caller owns the selection rule.
Ordinary lookup ignores the size. This removes a second implementation,
not a runtime pass: both versions stop at the first occupied pane.

With all panes empty, a weighted pane still beats a fixed pane, focus
breaks ties, then reading order. A fixed outer split does not make its
nested children fixed. The root itself has no parent size. No persisted
shape, public methods, settings, pins or extension interfaces changed.

Product: **+24/−30** (net **−6 lines, −131 bytes**), in ops.rs and tree.rs.

## Exact patch check

Desktop current: f00a3739aebe3b2aed6db43e5212dc491823747b.
Historical base: 8814d334d39484e34da734d324d1e34ff415cc53.
Dot: 85b21f10e605575f9978474993833a3f677f1541.

| Route | Before tree | After tree |
|---|---|---|
| Current | 6e0ab12e796228dfbeffaa7728c5f3c81f2379b0 | 5dc39d7fa25a5b8484e812bcfc435533ad523b53 |
| Pristine historical | b7e3b625a3a151f6c00b9c3ae013cd2a61c04b64 | 53a961ec3d7623ba61327a8664f173c44d3f818b |
| Historical + 131 Desktop patches | b4923d9146e5e4632f4abab501da42f986bf9558 | acc6086a7f37a249626ae5282e5b41c7609b23fe |

Each route passed strict application, duplicate rejection, whitespace and
exact reverse checks. Reversing all 131 predecessors restored the pristine
historical tree. Patch SHA-256:
1e0a2e4aef8ad1542f05cf2561037cedc814189cda78063422321ac86ab506f1.

## Native headless evidence

Current and composed historical proteus-tabs differ in open.rs (#0983).
The suite therefore ran independently on both source pairs. Rust 1.100.1:
**87/87 per side** (86 stock + one differential matrix) across four runs.
Each includes 8,960 states, 560 entirely empty, plus 125,440 lookup visits
checked for reading order and early return.
The four-pane matrix checks priority against a separate rank oracle,
including transient empty trees, missing focus, fixed-only siblings and
nested split sizes. The trace records which panes can close, validation,
command-chat choice and the complete serialized layout after removal.
Two extra checks cover a lone empty or populated root. The four traces were
byte-identical, SHA-256:
74ffbeb38eb41248e90ae6a4cc50ef26ee704452d2adf367133a7c2a9b2b21c8.
No GPUI rendering, live events, wall-clock or memory claims.
