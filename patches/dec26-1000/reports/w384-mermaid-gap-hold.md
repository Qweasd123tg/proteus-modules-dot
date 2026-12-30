# W383–384: HOLD — разреженный индекс Mermaid для расстояний между группами

TUI fresh base 4803a720d221f10d0d9c88b2f0606684d6597782, AGENTS checked. packages/cli-rs/crates/mermaid/src/flowchart/layout.rs pre0ddab484b6060e49f4ef6293f8f8124a40bad316→1463aae92c47b200a64e30e2cde186c346146204. Candidate SHA256 6d8279035160f8f36344a1a29217a0ff49fcdecb60eca4e2903d44ec202984f0, patch-id0e3258c0129e51464b5a4d6b42a3133b26f2bdce. Strict index apply/reverse. Source-only candidate no product or numbered patch.

Existing separate_top_level_items twice per layout scans all diagram.edges for each directed pair across adjacent ranks and for clearance. Matching temporary Vec<&Rc<Edge>> and cloned item IDs. Proposed per-directed-pair max gap (borrowed nested HashMap), previous rank slice and sparse outgoing traversal; same order_only, endpoint/node membership, frame/rank, direction and label gap, preserve geometry and all output.

Pinned native release isolated old/new actual opencode-mermaid libraries: 2/2 parity tests PASS 81.56s, 432 grid +24 extra Unicode/duplicate groups/cycle/no-subgraph exact geometry, 76 styled renders exact. Extracted gap micro with original parser/label/geometry and pinned deps 280 cases, 1/1 parity. Phase wall 7 A/A+B pairs (severe host noise AA20–96%, CPU below tick on fast paths): member-only30x30−99.97%, sparse−99.84%, multi-label−99.67%, dense12x12−95.81%, all7. Small2x2 member−87.01%7/7, sparse−53.89%6/7, labels−49.19%7/7.

Actual whole-layout 7 rotating pairs CPU/wall median:
- member2 −16.88/−13.68%5/7, AA103/96%
- sparse2 +6.08/−11.67%, AA24/23%
- labels2 +44.14/+29.48%2/7, AA46/48%
- member8 +21.19/+31.99%, AA57/84%
- sparse8 +46.10/+64.14%, AA90/83%
- labels6 −17.99/−18.01%6/7, AA33/34%
- dense6 +2.75/+2.02%, AA100/99%

Whole layout not convincingly faster; ordinary/sparse adverse and high variance. HOLD; no count. Future candidate may gate sparse indexing at size/edge-density where phase measured benefit matters, or remove unrelated repeated work from actual full profile after serial build quiet. Full TUI/APK/FPS not measured.