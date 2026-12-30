# HOLD: single row owners for mounted List/Lanes

Base Desktop `e4275495dc9f4ed2153f9e7c5ecfb0469cb1031e`; Git producer Extensions `deee58d276b56ec0b390fb5df99057ad2c4d9738`. Independent of tree-adoption PR #3115. Patch SHA256 `f1f06595fb6ab7e28d663e5c7aaa87bf7154995645e7462c49c597bc1c7d8921`, blob `115185e8a03cc7c78ac5c6c1bd7f2e3124a2d5e2`. All seven paths under src/declarative/{widget,lanes,list}.rs and src/ui/extensions/declarative/{fields,rows,lanes,list}.rs. No pin, protocol, extension, or vendor changes.

## Cause
The accepted parsed frame holds Vec<Row>; Rows<K> deep-copies every mounted row into Rc, even if only a few rows are visible. The graph/branch producer loads pages of 100 and sends an entire loaded list on explicit load more and relevant updates. Use Arc<Vec<Arc<Row>>> on both sides, sharing the frame's owners; callbacks retain only one immutable row. Equal refresh still returns without notify/measure/scroll changes but adopts new ownership; unchanged cursor logic is reused. No wire change (serde rc already enabled).

## Isolated evidence (not app/FPS)
Actual producer functions `graph_with_layout`, `panel_rows`, actual history-data/graph and SDK, synthetic realistic records including merge, refs, 40-hex IDs, author and three menu actions. 3200 rows lane wire 2,780,277 bytes, list 2,192,037. Pinned release source fixture parses exact old/new Row schema, calls checks (icon resolver fixture restricted to three actual fixture icons, not GPUI icon registry), runs extracted old/new mount/adoption and geometry width calculation, drops old frame as in Desktop, keeps one callback row. PSS sampled after each full update; delta over fixture before start. Seven alternating process pairs pinned CPU5; concurrent native build on CPU7, timing variable, CPU from schedstat includes PSS sampling. No native UI timing or whole-product claim.

| Scenario | Pss_Anon delta old/new KiB | CPU median old/new ms |
|---|---:|---:|
| Graph 3200 initial | 16308 / 9100 | 34.56 / 19.93 |
| List 3200 initial | 14392 / 7840 | 28.00 / 24.10 |
| Graph 3200 equal refresh x6 | 25672 / 18212 | 599.58 / 399.82 |
| Graph 3200 selection x6 | 25676 / 18212 | 270.29 / 234.17 |
| Graph 3200↔3300 x6 | 26180 / 18500 | 247.94 / 188.13 |
| List 3200↔3300 x6 | 22924 / 15948 | 147.39 / 124.00 |
| Graph 10 equal x40 | 108 / 88 | 10.43 / 11.85 |
| List 100 equal x24 | 724 / 516 | 19.19 / 34.84 |

Large initial graph won all seven CPU pairs; small list adverse 5/7 pairs (variable CPU, no A/A). **Do not merge yet**: need credible ordinary controls with no competing build, full-lifetime CPU and native List/Lanes shape/cursor/selection/menu/scroll/render. No promise of desktop total PSS. 6 actual wire parity scenarios + 2 extracted exact source tests passed, strict apply/reverse. Native validation pending. Equal refresh releases existing single frame allocation on UI instead of original two owners, may shift destructor work; inspect phase latency. Existing callbacks may retain individual old rows intentionally.