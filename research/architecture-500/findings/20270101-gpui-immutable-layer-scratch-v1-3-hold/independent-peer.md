# GPUI immutable layer scratch V1.3 actual phase independent HOLD, 2027-01-01
Base Desktop0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6. Product SHA665ca90e2c77c0ca328eef990a2351b84e63a97186e4c2a8dd2c4f8965d0ae84; exact fixture e19bc73bdf2b1d6f8386b9a447ee81f618559275a8b3bea356cf2c2385307e19; actual build receipt343ef5dab4c41e58e479c04010a7161d4cd7dab30c7fb136882846f0988f3bd5; actual ELF4fb95881bc0f2bc2f25602c2f4f2cb458357f8382121bcedd5fc7239137cb266; measurement receipt00bb54ae0fc1d04ce0335a4882d1ae3135c2a564ef142453307e63161ab396fb; exact V1.3 guard c042533396386146115f30a6d4dfb339659bccea88b4941d68514783fa14eca6 and runner059695b43c43baab592a6a5a0a06a2807757b5e7ca1b8461de1ce15536c4e4a5. Actual receipts and raw preserved in isolated results-v1-3 directory, no rerun/recompile/delete. Independently reconstructed **all 2002 stdout/stderr file identity SHA and byte size, 1001 receipts/order/owned-group clean exit, actual build/ELF hashes, 19 exact parity, 513 CPU+wall rows and 486 memory rows**; every case/digest/typed/scratch/count exact, no exclusion. CPU5, initial/minimum resources valid. Scope source-linked isolated projected record build, actual sorting and ownership freeze/held read/drop lifecycle; not actual full GUI rendering, app PSS/FPS, GPU or native semantic gate.
## Verdict: HOLD, no native B/count
Empty +33.94% (A126.28→B170.30 ns per drive, A/A4.62%, B above both9/9), single +13.66% (191.39→219.83ns A/A4.63%,7/9), path2 +11.83% (356.00→404.28ns A/A4.54%,9/9). Absolute added ~44/28/48ns; actual layer freeze frequency unmeasured, not a demonstrated whole app slowdown, but robust ordinary phase adverse. Large mono4096-single-owner +4.59% (A/A2.51%,6/9 above both). Held memory on two mixed mono/subpixel scenes PssAnon delta3280→2880 KiB (−400), scratch requested1,016,832→0B; but post-drop Pss delta184→1140 KiB (+956, every A0/A1/B sample exact baseline-normalized, 9/9 above both, AA0). Single-owner release132→132 and held8 stress484→164. Thus allocation interleave/owner count changes process allocator residency; not evidence of leaked live objects, but actual reproducible late cleanup adverse in fixture. Glibc adaptive mmap/arena allocation shift after early free plausible hypothesis only; no allocator tunings. HWM sampled approximate; 232 downward transitions across232 memory processes, maximum down244KiB; all preserved, no monotonicity or measured true peak assumption.
No scene-local principled threshold based on size/scratch capacity can rescue exact candidate (large ordinary two-owner effect despite same n as single and stress). A threshold could avoid small no-profit costs but cannot solve late release residency; extrapolating stress wins by filtering case/owner count is not valid. A new architecture could separate immutable typed record ownership from reusable sort workspace at real layer finish so no duplicate scratch is allocated/freed per immutable record; must prove clip/reentry and root recycled-frame behavior, avoid swapping oversized scratch into small frozen outputs (gather currently swaps buffers), then measure exact ordinary and multi-owner release again. Potential safe in-place permutation instead of duplicate gather may warrant separate source research only if not already attempted; no new patch or retune here. Actual gains remain phase-local negative documentation and uncounted.
## Complete per-case summary
CPU/wall per drive ns: A median of pair means, B median, median paired pct, median A/A absolute pct, B below/above both (of9). Memory held/post-drop PssAnon increments from each process baseline, medians KiB; scratch requested bytes for all held scenes exact; HWM maximum of three sampled VmHWM values KiB, not true high water. Paired memory deltas calculated on each triple (may differ from simple median subtraction). Root recycled scene has timing only.

| Case | CPU A→B ns | Δ CPU % | A/A % | B better/worse both | Δ wall % | scratch A→B B | held Δ PssKiB A→B (paired Δ) | dropped Δ PssKiB A→B (paired Δ) | sampled HWM A→B (paired Δ) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 126.281→170.303 | 33.937 | 4.615 | 0/9 | 33.636 | 0→0 | 4→4 (+0) | 8→8 (+0) | 1106→1140 (+34) |
| single | 191.389→219.828 | 13.66 | 4.63 | 0/7 | 13.673 | 0→0 | 4→4 (+0) | 8→8 (+0) | 1110→1080 (-2) |
| mono12-sorted | 758.733→723.941 | -3.118 | 12.703 | 3/1 | -3.156 | 96→0 | 12→12 (+0) | 12→12 (+0) | 1112→1140 (+28) |
| mono12-mixed | 884.135→912.01 | 2.365 | 7.147 | 0/5 | 2.385 | 1888→0 | 12→12 (+0) | 16→12 (-4) | 1116→1140 (+24) |
| mono64-sorted | 2645.287→2640.954 | -0.285 | 6.217 | 3/2 | -0.593 | 1024→0 | 48→48 (+0) | 48→48 (+0) | 1146→1120 (+6) |
| mono64-mixed | 3456.471→3267.532 | -6.777 | 6.063 | 5/2 | -6.567 | 15360→0 | 64→56 (-8) | 64→56 (-8) | 1162→1124 (-10) |
| mono512-mixed | 32169.836→26041.147 | -19.615 | 10.303 | 9/0 | -19.639 | 122880→0 | 452→384 (-68) | 436→136 (-300) | 1522→1516 (-38) |
| mono4096-sorted | 328224.208→251973.333 | -24.142 | 3.652 | 9/0 | -24.145 | 65536→0 | 2360→2328 (-32) | 168→136 (-32) | 3432→3396 (-32) |
| mono4096-single-owner | 396871.421→409575.483 | 4.587 | 2.513 | 1/6 | 4.394 | 508416→0 | 1680→1228 (-452) | 132→132 (+0) | 2780→2692 (-118) |
| mono4096-mixed | 290654.717→288924.992 | -0.6 | 4.989 | 3/4 | -0.589 | 1016832→0 | 3280→2880 (-400) | 184→1140 (+956) | 4382→4012 (-394) |
| mono4096-held8-stress | 455048.471→342200.475 | -26.867 | 6.594 | 9/0 | -26.851 | 4067328→0 | 12868→9576 (-3292) | 484→164 (-320) | 13970→10708 (-3262) |
| subpixel4096-mixed | 299939.767→283181.408 | -4.482 | 5.962 | 4/4 | -4.492 | 1016832→0 | 3280→2880 (-400) | 184→1140 (+956) | 4384→3956 (-398) |
| poly128-mixed | 6089.114→5706.681 | -3.827 | 3.086 | 5/1 | -3.865 | 26624→0 | 112→92 (-20) | 112→92 (-20) | 1212→1160 (-50) |
| poly128-wide-stress | 6528.023→6380.385 | -2.262 | 2.823 | 3/3 | -2.288 | 30720→0 | 118→96 (-22) | 118→96 (-22) | 1220→1168 (-52) |
| mixed4096 | 323786.079→302166.792 | -5.184 | 12.099 | 6/1 | -5.154 | 1623728→0 | 3688→3196 (-492) | 472→288 (-184) | 4786→4264 (-518) |
| mixed4096-sparse-stress | 356347.296→340178.325 | -2.066 | 3.025 | 6/2 | -2.065 | 1671176→0 | 3692→3200 (-492) | 476→292 (-184) | 4794→4272 (-494) |
| path2-owner-control | 356.004→404.28 | 11.826 | 4.538 | 0/9 | 11.893 | 608→0 | 4→4 (+0) | 8→8 (+0) | 1106→1080 (-6) |
| root4096-recycle | 190770.062→191055.833 | -1.082 | 4.995 | 2/3 | -1.496 | — | — | — | — |
| shared4096-owner | 287435.667→278596.625 | -1.48 | 7.729 | 3/2 | -1.474 | 1016832→1016832 | 3280→3280 (+0) | 184→184 (+0) | 4378→4408 (+30) |

Full normalized machine summary (all per-case CPU/wall and system memory metrics, no selective omission):
```json
{
 "summary": {
  "empty": {
   "cpu": [
    126.281,
    170.303,
    33.937,
    4.615,
    0,
    9
   ],
   "wall": [
    126.294,
    170.226,
    33.636,
    4.563,
    0,
    9
   ],
   "scratch": [
    0,
    0,
    0,
    0,
    0,
    0
   ],
   "typed": [
    0,
    0,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    0,
    0,
    0,
    2
   ],
   "pa1": [
    128,
    128,
    0,
    0,
    0,
    2
   ],
   "pa2": [
    132,
    132,
    0,
    0,
    0,
    2
   ],
   "held_delta": [
    4,
    4,
    0,
    0,
    0,
    0
   ],
   "release_delta": [
    8,
    8,
    0,
    0,
    0,
    0
   ],
   "rss1": [
    1102,
    1136,
    34,
    4,
    1,
    6
   ],
   "rss2": [
    1106,
    1140,
    34,
    4,
    1,
    6
   ],
   "hmax": [
    1106,
    1140,
    34,
    4,
    1,
    6
   ],
   "hdelta": [
    8,
    20,
    6,
    4,
    1,
    4
   ],
   "hdown": [
    0,
    0,
    0,
    0,
    0,
    0
   ]
  },
  "single": {
   "cpu": [
    191.389,
    219.828,
    13.66,
    4.63,
    0,
    7
   ],
   "wall": [
    191.402,
    219.708,
    13.673,
    4.735,
    0,
    7
   ],
   "scratch": [
    0,
    0,
    0,
    0,
    0,
    0
   ],
   "typed": [
    1088,
    1088,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    126,
    124,
    -2,
    4,
    1,
    1
   ],
   "pa1": [
    130,
    128,
    -2,
    4,
    1,
    1
   ],
   "pa2": [
    134,
    132,
    -2,
    4,
    1,
    1
   ],
   "held_delta": [
    4,
    4,
    0,
    0,
    0,
    0
   ],
   "release_delta": [
    8,
    8,
    0,
    0,
    0,
    0
   ],
   "rss1": [
    1106,
    1076,
    -2,
    56,
    2,
    1
   ],
   "rss2": [
    1110,
    1080,
    -2,
    56,
    2,
    1
   ],
   "hmax": [
    1110,
    1080,
    -2,
    56,
    2,
    1
   ],
   "hdelta": [
    10,
    4,
    -4,
    8,
    1,
    1
   ],
   "hdown": [
    0,
    0,
    0,
    0,
    0,
    0
   ]
  },
  "mono12-sorted": {
   "cpu": [
    758.733,
    723.941,
    -3.118,
    12.703,
    3,
    1
   ],
   "wall": [
    758.4,
    723.66,
    -3.156,
    12.538,
    3,
    1
   ],
   "scratch": [
    96,
    0,
    -96,
    0,
    9,
    0
   ],
   "typed": [
    4352,
    4352,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    0,
    0,
    2,
    1
   ],
   "pa1": [
    136,
    136,
    0,
    0,
    2,
    1
   ],
   "pa2": [
    136,
    136,
    0,
    0,
    2,
    1
   ],
   "held_delta": [
    12,
    12,
    0,
    0,
    0,
    0
   ],
   "release_delta": [
    12,
    12,
    0,
    0,
    0,
    0
   ],
   "rss1": [
    1112,
    1140,
    28,
    64,
    0,
    3
   ],
   "rss2": [
    1112,
    1140,
    28,
    64,
    0,
    3
   ],
   "hmax": [
    1112,
    1140,
    28,
    64,
    0,
    3
   ],
   "hdelta": [
    14,
    24,
    6,
    12,
    0,
    4
   ],
   "hdown": [
    0,
    0,
    0,
    0,
    0,
    0
   ]
  },
  "mono12-mixed": {
   "cpu": [
    884.135,
    912.01,
    2.365,
    7.147,
    0,
    5
   ],
   "wall": [
    890.948,
    912.195,
    2.385,
    7.224,
    0,
    5
   ],
   "scratch": [
    1888,
    0,
    -1888,
    0,
    9,
    0
   ],
   "typed": [
    3904,
    3904,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    126,
    124,
    -2,
    4,
    0,
    1
   ],
   "pa1": [
    138,
    136,
    -2,
    4,
    0,
    1
   ],
   "pa2": [
    142,
    136,
    -6,
    4,
    7,
    1
   ],
   "held_delta": [
    12,
    12,
    0,
    0,
    0,
    0
   ],
   "release_delta": [
    16,
    12,
    -4,
    0,
    9,
    0
   ],
   "rss1": [
    1112,
    1140,
    28,
    60,
    2,
    3
   ],
   "rss2": [
    1116,
    1140,
    24,
    60,
    3,
    3
   ],
   "hmax": [
    1116,
    1140,
    24,
    60,
    3,
    3
   ],
   "hdelta": [
    12,
    8,
    -4,
    0,
    6,
    3
   ],
   "hdown": [
    0,
    0,
    0,
    0,
    0,
    0
   ]
  },
  "mono64-sorted": {
   "cpu": [
    2645.287,
    2640.954,
    -0.285,
    6.217,
    3,
    2
   ],
   "wall": [
    2649.111,
    2643.837,
    -0.593,
    6.287,
    3,
    2
   ],
   "scratch": [
    1024,
    0,
    -1024,
    0,
    9,
    0
   ],
   "typed": [
    34816,
    34816,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    2,
    4,
    0,
    3
   ],
   "pa1": [
    172,
    172,
    2,
    4,
    0,
    3
   ],
   "pa2": [
    172,
    172,
    2,
    4,
    0,
    3
   ],
   "held_delta": [
    48,
    48,
    0,
    0,
    0,
    0
   ],
   "release_delta": [
    48,
    48,
    0,
    0,
    0,
    0
   ],
   "rss1": [
    1146,
    1120,
    6,
    8,
    1,
    5
   ],
   "rss2": [
    1146,
    1120,
    6,
    8,
    1,
    5
   ],
   "hmax": [
    1146,
    1120,
    6,
    8,
    1,
    5
   ],
   "hdelta": [
    44,
    44,
    0,
    0,
    1,
    2
   ],
   "hdown": [
    0,
    0,
    0,
    0,
    0,
    0
   ]
  },
  "mono64-mixed": {
   "cpu": [
    3456.471,
    3267.532,
    -6.777,
    6.063,
    5,
    2
   ],
   "wall": [
    3456.932,
    3268.014,
    -6.567,
    6.003,
    5,
    2
   ],
   "scratch": [
    15360,
    0,
    -15360,
    0,
    9,
    0
   ],
   "typed": [
    34816,
    34816,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    0,
    0,
    2,
    0
   ],
   "pa1": [
    188,
    180,
    -8,
    0,
    9,
    0
   ],
   "pa2": [
    188,
    180,
    -8,
    0,
    9,
    0
   ],
   "held_delta": [
    64,
    56,
    -8,
    0,
    9,
    0
   ],
   "release_delta": [
    64,
    56,
    -8,
    0,
    9,
    0
   ],
   "rss1": [
    1162,
    1124,
    -10,
    8,
    7,
    1
   ],
   "rss2": [
    1162,
    1124,
    -10,
    8,
    7,
    1
   ],
   "hmax": [
    1162,
    1124,
    -10,
    8,
    7,
    1
   ],
   "hdelta": [
    70,
    52,
    -8,
    4,
    6,
    1
   ],
   "hdown": [
    0,
    0,
    0,
    0,
    0,
    0
   ]
  },
  "mono512-mixed": {
   "cpu": [
    32169.836,
    26041.147,
    -19.615,
    10.303,
    9,
    0
   ],
   "wall": [
    32194.027,
    26066.643,
    -19.639,
    10.294,
    9,
    0
   ],
   "scratch": [
    122880,
    0,
    -122880,
    0,
    9,
    0
   ],
   "typed": [
    278528,
    278528,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    0,
    0,
    2,
    1
   ],
   "pa1": [
    578,
    508,
    -68,
    4,
    9,
    0
   ],
   "pa2": [
    562,
    260,
    -300,
    4,
    9,
    0
   ],
   "held_delta": [
    452,
    384,
    -68,
    0,
    9,
    0
   ],
   "release_delta": [
    436,
    136,
    -300,
    0,
    9,
    0
   ],
   "rss1": [
    1522,
    1516,
    -38,
    4,
    8,
    0
   ],
   "rss2": [
    1506,
    1268,
    -270,
    4,
    9,
    0
   ],
   "hmax": [
    1522,
    1516,
    -38,
    4,
    8,
    0
   ],
   "hdelta": [
    450,
    384,
    -68,
    0,
    9,
    0
   ],
   "hdown": [
    1,
    1,
    0,
    0,
    2,
    0
   ]
  },
  "mono4096-sorted": {
   "cpu": [
    328224.208,
    251973.333,
    -24.142,
    3.652,
    9,
    0
   ],
   "wall": [
    328276.95,
    252005.533,
    -24.145,
    3.667,
    9,
    0
   ],
   "scratch": [
    65536,
    0,
    -65536,
    0,
    9,
    0
   ],
   "typed": [
    2228224,
    2228224,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    0,
    0,
    2,
    0
   ],
   "pa1": [
    2484,
    2452,
    -32,
    0,
    9,
    0
   ],
   "pa2": [
    292,
    260,
    -32,
    0,
    9,
    0
   ],
   "held_delta": [
    2360,
    2328,
    -32,
    0,
    9,
    0
   ],
   "release_delta": [
    168,
    136,
    -32,
    0,
    9,
    0
   ],
   "rss1": [
    3432,
    3396,
    -32,
    4,
    6,
    1
   ],
   "rss2": [
    1240,
    1204,
    -32,
    4,
    6,
    1
   ],
   "hmax": [
    3432,
    3396,
    -32,
    4,
    6,
    1
   ],
   "hdelta": [
    2356,
    2324,
    -32,
    0,
    9,
    0
   ],
   "hdown": [
    1,
    1,
    0,
    0,
    0,
    0
   ]
  },
  "mono4096-single-owner": {
   "cpu": [
    396871.421,
    409575.483,
    4.587,
    2.513,
    1,
    6
   ],
   "wall": [
    396915.217,
    409584.4,
    4.394,
    2.517,
    1,
    6
   ],
   "scratch": [
    508416,
    0,
    -508416,
    0,
    9,
    0
   ],
   "typed": [
    1114112,
    1114112,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    0,
    4,
    0,
    2
   ],
   "pa1": [
    1804,
    1352,
    -452,
    4,
    9,
    0
   ],
   "pa2": [
    256,
    256,
    0,
    4,
    0,
    2
   ],
   "held_delta": [
    1680,
    1228,
    -452,
    0,
    9,
    0
   ],
   "release_delta": [
    132,
    132,
    0,
    0,
    0,
    0
   ],
   "rss1": [
    2780,
    2360,
    -450,
    4,
    9,
    0
   ],
   "rss2": [
    1232,
    1264,
    2,
    4,
    1,
    3
   ],
   "hmax": [
    2780,
    2692,
    -118,
    4,
    9,
    0
   ],
   "hdelta": [
    1682,
    1576,
    -116,
    8,
    9,
    0
   ],
   "hdown": [
    1,
    0,
    -1,
    0,
    9,
    0
   ]
  },
  "mono4096-mixed": {
   "cpu": [
    290654.717,
    288924.992,
    -0.6,
    4.989,
    3,
    4
   ],
   "wall": [
    290761.821,
    288965.692,
    -0.589,
    4.988,
    3,
    4
   ],
   "scratch": [
    1016832,
    0,
    -1016832,
    0,
    9,
    0
   ],
   "typed": [
    2228224,
    2228224,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    2,
    4,
    1,
    2
   ],
   "pa1": [
    3404,
    3004,
    -398,
    4,
    9,
    0
   ],
   "pa2": [
    308,
    1264,
    958,
    4,
    0,
    9
   ],
   "held_delta": [
    3280,
    2880,
    -400,
    0,
    9,
    0
   ],
   "release_delta": [
    184,
    1140,
    956,
    0,
    0,
    9
   ],
   "rss1": [
    4382,
    4012,
    -394,
    56,
    9,
    0
   ],
   "rss2": [
    1286,
    2272,
    962,
    56,
    0,
    9
   ],
   "hmax": [
    4382,
    4012,
    -394,
    56,
    9,
    0
   ],
   "hdelta": [
    3284,
    2876,
    -400,
    16,
    9,
    0
   ],
   "hdown": [
    1,
    1,
    0,
    0,
    0,
    0
   ]
  },
  "mono4096-held8-stress": {
   "cpu": [
    455048.471,
    342200.475,
    -26.867,
    6.594,
    9,
    0
   ],
   "wall": [
    455036.508,
    342286.183,
    -26.851,
    6.511,
    9,
    0
   ],
   "scratch": [
    4067328,
    0,
    -4067328,
    0,
    9,
    0
   ],
   "typed": [
    8912896,
    8912896,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    126,
    124,
    -2,
    4,
    0,
    2
   ],
   "pa1": [
    12994,
    9700,
    -3294,
    4,
    9,
    0
   ],
   "pa2": [
    610,
    288,
    -322,
    4,
    9,
    0
   ],
   "held_delta": [
    12868,
    9576,
    -3292,
    0,
    9,
    0
   ],
   "release_delta": [
    484,
    164,
    -320,
    0,
    9,
    0
   ],
   "rss1": [
    13970,
    10708,
    -3262,
    60,
    9,
    0
   ],
   "rss2": [
    1586,
    1296,
    -290,
    60,
    9,
    0
   ],
   "hmax": [
    13970,
    10708,
    -3262,
    60,
    9,
    0
   ],
   "hdelta": [
    12874,
    9580,
    -3294,
    20,
    9,
    0
   ],
   "hdown": [
    1,
    1,
    0,
    0,
    0,
    0
   ]
  },
  "subpixel4096-mixed": {
   "cpu": [
    299939.767,
    283181.408,
    -4.482,
    5.962,
    4,
    4
   ],
   "wall": [
    299875.746,
    283251.15,
    -4.492,
    5.893,
    4,
    4
   ],
   "scratch": [
    1016832,
    0,
    -1016832,
    0,
    9,
    0
   ],
   "typed": [
    2228224,
    2228224,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    126,
    124,
    -2,
    0,
    4,
    2
   ],
   "pa1": [
    3406,
    3004,
    -402,
    0,
    9,
    0
   ],
   "pa2": [
    310,
    1264,
    954,
    0,
    0,
    9
   ],
   "held_delta": [
    3280,
    2880,
    -400,
    0,
    9,
    0
   ],
   "release_delta": [
    184,
    1140,
    956,
    0,
    0,
    9
   ],
   "rss1": [
    4384,
    3956,
    -398,
    64,
    9,
    0
   ],
   "rss2": [
    1288,
    2216,
    958,
    64,
    0,
    9
   ],
   "hmax": [
    4384,
    3956,
    -398,
    64,
    9,
    0
   ],
   "hdelta": [
    3284,
    2876,
    -404,
    8,
    9,
    0
   ],
   "hdown": [
    1,
    1,
    0,
    0,
    0,
    0
   ]
  },
  "poly128-mixed": {
   "cpu": [
    6089.114,
    5706.681,
    -3.827,
    3.086,
    5,
    1
   ],
   "wall": [
    6093.154,
    5710.118,
    -3.865,
    3.092,
    5,
    1
   ],
   "scratch": [
    26624,
    0,
    -26624,
    0,
    9,
    0
   ],
   "typed": [
    65536,
    65536,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    0,
    4,
    0,
    1
   ],
   "pa1": [
    236,
    216,
    -20,
    4,
    9,
    0
   ],
   "pa2": [
    236,
    216,
    -20,
    4,
    9,
    0
   ],
   "held_delta": [
    112,
    92,
    -20,
    0,
    9,
    0
   ],
   "release_delta": [
    112,
    92,
    -20,
    0,
    9,
    0
   ],
   "rss1": [
    1212,
    1160,
    -50,
    64,
    6,
    0
   ],
   "rss2": [
    1212,
    1160,
    -50,
    64,
    6,
    0
   ],
   "hmax": [
    1212,
    1160,
    -50,
    64,
    6,
    0
   ],
   "hdelta": [
    116,
    88,
    -24,
    8,
    8,
    0
   ],
   "hdown": [
    0,
    0,
    0,
    0,
    0,
    0
   ]
  },
  "poly128-wide-stress": {
   "cpu": [
    6528.023,
    6380.385,
    -2.262,
    2.823,
    3,
    3
   ],
   "wall": [
    6527.285,
    6377.948,
    -2.288,
    2.903,
    3,
    3
   ],
   "scratch": [
    30720,
    0,
    -30720,
    0,
    9,
    0
   ],
   "typed": [
    65536,
    65536,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    2,
    4,
    0,
    1
   ],
   "pa1": [
    242,
    220,
    -22,
    0,
    9,
    0
   ],
   "pa2": [
    242,
    220,
    -22,
    0,
    9,
    0
   ],
   "held_delta": [
    118,
    96,
    -22,
    4,
    9,
    0
   ],
   "release_delta": [
    118,
    96,
    -22,
    4,
    9,
    0
   ],
   "rss1": [
    1220,
    1168,
    -52,
    4,
    6,
    3
   ],
   "rss2": [
    1220,
    1168,
    -52,
    4,
    6,
    3
   ],
   "hmax": [
    1220,
    1168,
    -52,
    4,
    6,
    3
   ],
   "hdelta": [
    122,
    92,
    -30,
    4,
    9,
    0
   ],
   "hdown": [
    0,
    0,
    0,
    0,
    0,
    0
   ]
  },
  "mixed4096": {
   "cpu": [
    323786.079,
    302166.792,
    -5.184,
    12.099,
    6,
    1
   ],
   "wall": [
    323718.021,
    302079.017,
    -5.154,
    12.127,
    6,
    1
   ],
   "scratch": [
    1623728,
    0,
    -1623728,
    0,
    9,
    0
   ],
   "typed": [
    2359264,
    2359264,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    126,
    124,
    -2,
    4,
    3,
    1
   ],
   "pa1": [
    3814,
    3320,
    -494,
    4,
    9,
    0
   ],
   "pa2": [
    598,
    412,
    -186,
    4,
    9,
    0
   ],
   "held_delta": [
    3688,
    3196,
    -492,
    0,
    9,
    0
   ],
   "release_delta": [
    472,
    288,
    -184,
    0,
    9,
    0
   ],
   "rss1": [
    4786,
    4264,
    -518,
    4,
    9,
    0
   ],
   "rss2": [
    1570,
    1356,
    -210,
    4,
    9,
    0
   ],
   "hmax": [
    4786,
    4264,
    -518,
    4,
    9,
    0
   ],
   "hdelta": [
    3686,
    3192,
    -494,
    4,
    9,
    0
   ],
   "hdown": [
    1,
    1,
    0,
    0,
    0,
    0
   ]
  },
  "mixed4096-sparse-stress": {
   "cpu": [
    356347.296,
    340178.325,
    -2.066,
    3.025,
    6,
    2
   ],
   "wall": [
    356418.15,
    340786.242,
    -2.065,
    3.023,
    6,
    2
   ],
   "scratch": [
    1671176,
    0,
    -1671176,
    0,
    9,
    0
   ],
   "typed": [
    2359264,
    2359264,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    126,
    124,
    0,
    4,
    2,
    0
   ],
   "pa1": [
    3818,
    3324,
    -492,
    4,
    9,
    0
   ],
   "pa2": [
    602,
    416,
    -184,
    4,
    9,
    0
   ],
   "held_delta": [
    3692,
    3200,
    -492,
    0,
    9,
    0
   ],
   "release_delta": [
    476,
    292,
    -184,
    0,
    9,
    0
   ],
   "rss1": [
    4794,
    4272,
    -494,
    4,
    9,
    0
   ],
   "rss2": [
    1578,
    1364,
    -186,
    4,
    9,
    0
   ],
   "hmax": [
    4794,
    4272,
    -494,
    4,
    9,
    0
   ],
   "hdelta": [
    3694,
    3196,
    -494,
    4,
    9,
    0
   ],
   "hdown": [
    1,
    1,
    0,
    0,
    0,
    0
   ]
  },
  "path2-owner-control": {
   "cpu": [
    356.004,
    404.28,
    11.826,
    4.538,
    0,
    9
   ],
   "wall": [
    355.75,
    404.013,
    11.893,
    4.423,
    0,
    9
   ],
   "scratch": [
    608,
    0,
    -608,
    0,
    9,
    0
   ],
   "typed": [
    1216,
    1216,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    0,
    4,
    1,
    0
   ],
   "pa1": [
    128,
    128,
    0,
    4,
    1,
    0
   ],
   "pa2": [
    132,
    132,
    0,
    4,
    1,
    0
   ],
   "held_delta": [
    4,
    4,
    0,
    0,
    0,
    0
   ],
   "release_delta": [
    8,
    8,
    0,
    0,
    0,
    0
   ],
   "rss1": [
    1102,
    1076,
    -6,
    4,
    4,
    1
   ],
   "rss2": [
    1106,
    1080,
    -6,
    4,
    4,
    1
   ],
   "hmax": [
    1106,
    1080,
    -6,
    4,
    4,
    1
   ],
   "hdelta": [
    12,
    4,
    0,
    12,
    2,
    2
   ],
   "hdown": [
    0,
    0,
    0,
    0,
    0,
    0
   ]
  },
  "root4096-recycle": {
   "cpu": [
    190770.062,
    191055.833,
    -1.082,
    4.995,
    2,
    3
   ],
   "wall": [
    190842.213,
    191097.117,
    -1.496,
    5.367,
    2,
    3
   ]
  },
  "shared4096-owner": {
   "cpu": [
    287435.667,
    278596.625,
    -1.48,
    7.729,
    3,
    2
   ],
   "wall": [
    287505.558,
    278657.292,
    -1.474,
    7.736,
    3,
    2
   ],
   "scratch": [
    1016832,
    1016832,
    0,
    0,
    0,
    0
   ],
   "typed": [
    2228224,
    2228224,
    0,
    0,
    0,
    0
   ],
   "pa0": [
    124,
    124,
    0,
    4,
    1,
    1
   ],
   "pa1": [
    3404,
    3404,
    0,
    4,
    1,
    1
   ],
   "pa2": [
    308,
    308,
    0,
    4,
    1,
    1
   ],
   "held_delta": [
    3280,
    3280,
    0,
    0,
    0,
    0
   ],
   "release_delta": [
    184,
    184,
    0,
    0,
    0,
    0
   ],
   "rss1": [
    4378,
    4408,
    30,
    36,
    1,
    4
   ],
   "rss2": [
    1282,
    1312,
    30,
    36,
    1,
    4
   ],
   "hmax": [
    4378,
    4408,
    30,
    36,
    1,
    4
   ],
   "hdelta": [
    3276,
    3276,
    0,
    0,
    0,
    4
   ],
   "hdown": [
    1,
    1,
    0,
    0,
    0,
    0
   ]
  }
 },
 "vmhwm_down_count": 232,
 "min_step": -244,
 "down_processes": 232
}
```
