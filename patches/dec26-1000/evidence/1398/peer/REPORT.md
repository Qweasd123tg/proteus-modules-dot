# Independent gallery projection V2 peer review

Conditional GO for serial native gate; no native application run, GPU/FPS, whole-app memory or production edit claimed.

Exact artifact: /tmp/tui-gallery-projection-v2/candidate-v2-full.patch SHA256 605f72b7cc2dce35b9249f0e9f680e891abfe63e75123ffc968dfdc521dadbdc. TUI base ce0fb189766649bf7780018b6e11c98e517b1fb9.
Existing fixture source SHA256 412306eb820d80df2a97ecd36fe7cecbb9125e96dba895814480d93fa0013836. The existing fixture executable has since been removed; no executable hash captured. Independent scratch fixture.rs SHA256 a13e21d822f7fa9b73c9761f683195a0b6affa1350cfb20a3b7161706c512a90, changed only both println expressions to emit absolute per-page times as well as relative wall. Original exact pinned Rust1.100.1 -O / existing dependency rlibs, same build flags. Own generated executable removed after the runs; build.py and source retained.

## Source certificate
- content_key memo is thread-local; lookups do not mutate keys. Every capacity clear increments an epoch; saturating max disables certification. The same epoch now participates in ProjectionStamp.
- selection_certified examines all source keys and current selection, reports unstable if any data: source falls back to its same URI Arc (including invalid base64, and a later approximate memo-key insert). File path precedence, content-key hash/reference and fallback equality remain unchanged; no cached failed decode assumption.
- A successful pass with no epoch change and no unresolved data URI has durable keys until next clear, including same-memo-key variants, because existing hits never overwrite keys. Self-eviction inside selection disqualifies the stamp. External eviction, including a filmstrip/tile during progress, changes the next observed epoch. Existing approximate memo collision behavior is not fixed nor frozen across evictions.
- Current item after user navigation comes from the existing certified dedup list; each retained source was certified. Repeating identical projection finds that same item in the same position. Missing selection retains the old gallery and invalidates stamp. Follow clears prior stamp.
- scan current guard, new Rc scan identity, changed-projection invalidation, flushed state revision, monotonic found_count are still required; gallery inputs depend on those, immutable startup locality/home, and exact scan groups/head/revert state. No new retained media owner. Inspection found no hidden mutation in message_media/loaded/mentioned gallery helpers or file existence reads.
- Reading/progress/paint_count/build_filmstrip remain executed; no reentrant callback between stamp capture and synchronous projection/selection; view items/index/stamp set before paint calls. Epoch is checked again at next show if a callback or filmstrip caused clear. No new RefCell borrow spanning progress/painting.
- Existing source test fixture covers 10,368 matched gallery/selection model steps and actual memo external/self eviction, malformed collision (reported by author parity.txt). Peer did not independently run native integration. Native gate includes test selection_certificate_observes_memo_evictions_and_unresolved_data and actual media integration.

## Independently observed controls
CPU4, existing executable:
  taskset -c 4 /tmp/tui-gallery-projection-v2/fixture single 1 8192
First-new-media 7 independent brackets of 8192 single-page fixtures. Ratio order A/A wall, B/A wall, A/A CPU, B/A CPU; A reference mean of first/last bracket.
1.035 .714 1.026 .694
.641 1.025 .653 1.027
1.001 .905 .972 .911
1.322 .887 1.274 .908
8.175 1.475 8.124 1.457
1.170 1.392 1.134 1.364
7.531 .588 7.392 .591
Median B/A wall .905, CPU .911; A/A wall 1.170. Strong host/allocator/measurement variation (8.175 A/A).

Independent source rebuild, printf only:
  taskset -c 4 python /tmp/render-gallery-peer/build.py
  taskset -c 4 /tmp/render-gallery-peer/fixture single 1 8192
  taskset -c 4 /tmp/render-gallery-peer/fixture single 0 8192
  taskset -c 4 /tmp/render-gallery-peer/fixture single 4 8192

Raw observed wall and CPU microseconds/page in A,A,B,A bracket order; AA and B are relative wall ratios, not app-wide.
First new media (kind=1):
wall us=7.514/8.299/8.230/6.456; cpu us=7.324/8.301/8.301/6.836 ; AA=1.188 B=1.178
wall us=8.367/12.868/7.052/7.637; cpu us=8.308/12.903/6.836/7.324 ; AA=1.608 B=0.881
wall us=7.093/6.855/7.193/6.248; cpu us=6.836/6.964/6.836/6.347 ; AA=1.028 B=1.078
wall us=7.850/18.034/6.660/10.289; cpu us=7.770/18.038/6.835/10.254 ; AA=1.988 B=0.734
wall us=14.218/14.189/13.213/9.317; cpu us=14.007/14.176/13.458/9.276 ; AA=1.206 B=1.123
wall us=16.002/9.750/7.316/7.179; cpu us=16.114/9.741/7.323/7.325 ; AA=0.841 B=0.631
wall us=14.678/7.525/5.787/6.074; cpu us=14.744/7.324/5.860/5.836 ; AA=0.725 B=0.558
A bracket means median 9.070us, B median 7.193us; paired median B/A wall .881. Not evidence of speedup on ordinary route: A/A also highly variable.

First media-free page (kind=0):
wall us=8.360/7.915/5.936/5.083; cpu us=8.301/7.879/5.859/4.884 ; AA=1.178 B=0.883
wall us=5.371/6.118/5.732/5.968; cpu us=5.372/5.858/5.372/5.860 ; AA=1.079 B=1.011
wall us=10.447/7.909/5.512/5.712; cpu us=10.742/7.758/5.372/5.733 ; AA=0.979 B=0.682
wall us=5.360/9.596/13.536/7.585; cpu us=5.371/9.295/13.653/7.813 ; AA=1.483 B=2.091
wall us=10.068/11.356/9.646/6.453; cpu us=9.766/11.300/9.293/6.348 ; AA=1.375 B=1.168
wall us=30.729/4.328/4.887/4.559; cpu us=30.793/4.394/4.883/4.394 ; AA=0.245 B=0.277
wall us=7.824/4.568/8.131/7.162; cpu us=7.796/4.395/8.417/7.501 ; AA=0.610 B=1.085
Paired median B/A wall 1.011.

EOF (kind=4):
wall us=7.331/5.502/5.558/5.761; cpu us=7.300/5.371/5.372/5.859 ; AA=0.841 B=0.849
wall us=7.002/5.157/4.607/5.651; cpu us=7.324/4.884/4.394/5.372 ; AA=0.815 B=0.728
wall us=5.927/21.533/7.332/7.670; cpu us=5.894/21.996/7.321/7.813 ; AA=3.167 B=1.079
wall us=5.707/6.850/5.394/9.963; cpu us=5.859/6.844/5.367/9.766 ; AA=0.874 B=0.689
wall us=8.568/5.223/5.758/5.786; cpu us=8.614/5.380/5.864/5.864 ; AA=0.728 B=0.802
wall us=5.507/5.265/21.963/4.773; cpu us=5.860/5.369/22.950/4.882 ; AA=1.024 B=4.273
wall us=6.396/5.906/5.719/6.237; cpu us=6.328/5.846/5.860/6.347 ; AA=0.935 B=0.905
Paired median B/A wall .849.

Conclusion: previous ordinary first-media reported 1.42x wall/CPU not reproduced on two independent CPU4 runs. No stable material ordinary regression observed; timing noise limits any precise claim. V2 fixes V1's memo-cache equivalence defect. Conditional GO for native gate; do not claim product speed/whole-app gain from these controls, and hold if native tests or stable real ordinary workload shows material loss.
