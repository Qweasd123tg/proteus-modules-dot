# Desktop SVG raster key equality V1 — isolated phase GO, product HOLD

**Status:** standalone candidate, not an accepted/numbered optimization. The frozen isolated System phase met the predeclared target and ordinary-control formal gate. Ordinary directional risk and native applicability are unresolved. Do not merge into an application branch or increment the accepted count on this report.

## Actual base and change

Desktop base: `413174aefabab1876ab9712aee37a784cf59a40e`.

| Product file | Before Git blob | After Git blob |
|---|---|---|
| `src/declarative/widget.rs` | `72fbe36bec703bf77054b527138344799a0f0939` | `b63e6e3554b4795353f3e88c97802f67b8e8104a` |
| `src/ui/extensions/declarative/images.rs` | `ab7aaa0bd63ab71cf1ca82e00b9377a3668326f0` | `e09dc01a287abe64202628e59b710bda231df695` |

Standalone diff: 7038 bytes, SHA-256 `662a05b575922181681c15895de259b0d14583d5b732393780a1710fec49fe7e`. Both actual base Git blobs were fetched at the exact revision and independently computed Git blob SHA-1 matched. The two changed files were strictly applied and reversed in memory using the generated unified hunk ranges and exact contexts, recovering the original bytes. No fuzzy matching and no product checkout or Git action. An actual native `git apply`/compile gate remains pending.

Exact source SHA-256:
* `src/declarative/widget.rs`: 36604 B `63ecf79afaf7fd05d8339f26e924bf4662da2556d5753a4c79e746e4b2ed32f2` → 36866 B `8e8c00cbf938a3c733c15df113d241d8addf9fbadb57515ca47271df7daad58c`.
* `src/ui/extensions/declarative/images.rs`: 33057 B `3daa88cca0a46ffb66a815ee112bf1054469f372df0a237d5a1050fd6e14b77e` → 38441 B `0a814b398eaf582ffe2f40a0bb0f38a4740aef30df773249c8c1e3e02349b6be`.

### Cause and minimum necessary work

`src/ui/extensions/declarative/images.rs` uses a shared bounded bitmap LRU. A raster key has immutable SVG source text and raster dimensions. The original key compares source first and size second. For long, independently allocated SVG strings with largely identical prefixes, the actual linear LRU lookup repeatedly compares long unequal strings even though the immutable source digest was cached by the renderer's pre-existing hashed maps.

The candidate checks dimensions first, retains original short-icon identity/text behavior, observes an already initialized long-source digest without computing it, and rejects only unequal **present** digests. Equal or absent digests always fall back to exact source bytes. Equal length and pointer identity remain a safe shortcut. The renderer key's manual Hash preserves original field order and identity; public `SvgSource` Hash/Borrow, parser, validation, budget, eviction, owner lifetime, and rendered data are unchanged. No additional dependencies, pin changes, contract changes, or unsafe code. Existing scene leases bypass fresh resolution; the improvement concerns fresh lookup paths only. The patch adds source-level tests; those tests have not been compiled in native Desktop.

## Isolated measurement

Actual source extraction uses the pinned `SvgSource`, XML validator, `SourceKey`/`Key`, raster sizing, and original generic bounded `BitmapLru`/extension cache alias. The value is an ID sentinel, **not** the native Bitmap, GPUI renderer, texture, or scene lease. Actual A/B ELFs independently linked with Rust 1.100.1, optimized direct-Cargo release opt3/thin-LTO/codegen-units=1 and identical locked 10-registry-package closure. Actual Cargo metadata contained the fixture root + 10 registry nodes. System allocator only. No allocation counter. No native application/GPUI/FPS/render/pixel measurement.

* Fixture source identities: extracted A/B renderer modules SHA-256 `f99e7fc12bef8fb7c0e319c3ca897be30759c0120b979786218cd4112426b4eb` / `a08ac40fffa306446cfc87556fecee777f64ea9a975136a7b2d1f53eb9f52c40`; extracted A/B `SvgSource` modules `7ff8bf37e87706441c99cfeb6830656c91653d3d83cefefe82106c6d7eb3cd9f` / `a95c985e6e7bbad6bd9cad1e9f14f3a560ff853ca2e13cd9b24a068040aae19d`; common phase source SHA-256 `bd887863b759cbaf9e3f388295d3564a5f8dc9a45fb493523b377d41b1706955`. The two common fixture-only visibility correction files are not part of the product diff.
* A ELF 6,037,192 bytes, SHA-256 `09ccd5415d15f509513df5a4e4d5e0bdc007c9374c05f46e2a4b9cc3dd0a04e3`.
* B ELF 6,041,616 bytes, SHA-256 `23bb3390d50071b5941a714fcbf746d1caf5c3a2d7c38b333f08d609fe741045`.
* **Fixture** test lists 15/16 including one ignored timing test. Actual ordinary parity 14/15 passed; only additional B test checks deterministic digest collision rejection/fallback. Exact 19 normalized oracle traces, 16,680 probes per variant; SHA-256 `bdb428734da2429823c0cb87adb574387e5e9f293efa06f548ab5e39d0d2ac93`. Exact returned IDs and usage were asserted per step. Fixture also checks owner retirement, eviction, independent source content, uninitialized digests, and borrowed-string hash behavior.
* Timing: 19 cases, 9 balanced AAB/ABA/BAA groups each, 513 sequential fresh children (342 A, 171 B), 8,266,752 probes total. All expected ordinals/order/checksums/protocol/cleanup and input identities verified independently. Complete SHA-256 `7653ed86291cf848816f7db495bfece0489b657571db86f66dfd3a35ad9691ea`; raw 672,204 bytes SHA-256 `7d89a0b3e51bc0a88b694549b1840ee2f483afcbc85a7c3012ad09ef88d59969`; summary SHA-256 `d81d6d153efdab89ac1598610d8581921efdbee13a6397d18141df3d76b3daf7`; plan SHA-256 `99f336126d3baa93928a4280bd53bcb52bdcfd44eb77c7b0d2566a97ba7fece3`.
* Release disassembly of actual generic LRU lookup: A `0x5ab80`, `bcmp` at `0x5ac5c` then dimensions at `0x5ac6a/71`; B `0x5b070`, dimensions first in both deque loops (`0x5b130/137`, `0x5b230/237`), long-source threshold 32768, cached-digest state/compare (`0x5b180–1ba`, `0x5b273–2aa`) rejects distinct-present digests and falls back to `bcmp` at `0x5b10c/5b1fe` for equal/absent digests. No digest initialization on this lookup path. This is compiler-output diagnosis, not assembly replacement.

### Timing results

A is median of the within-triplet means of two independent A controls; B is median of the nine B values. The paired delta is median of the per-triplet B/A-mid change (not necessarily the ratio of the displayed medians). A/A is median absolute control-pair spread; wins:above is number of the nine B values below both/above both A controls. Absolute times are exact nanoseconds per **specified batch**, with no normalization to overall application. Rust timed wall covers lookup/insert and checksum loop; external own-process CPU bracket includes post-clock checks and protocol. This is not pure hot-function CPU.

| Case | Batch / probes | Timed wall A → B ns | Paired delta / A/A / wins:above | Handshake CPU A → B ns | Paired delta / A/A / wins:above |
|---|---:|---:|---:|---:|---:|
| reverse-long-late | 128 / 2048 | 144323440.5 → 187781 | -99.870% / 3.566% / 9:0 | 142865906 → 240200 | -99.836% / 3.651% / 9:0 |
| reverse-long-early | 128 / 2048 | 280767 → 198968 | -31.630% / 12.535% / 8:0 | 342966.5 → 230749 | -34.996% / 5.625% / 8:0 |
| mru-long | 128 / 2048 | 308125531 → 168985 | -99.945% / 2.702% / 9:0 | 308176727.5 → 195016 | -99.937% / 2.701% / 9:0 |
| oldest-long | 128 / 2048 | 131609.5 → 121014 | -0.029% / 10.292% / 3:2 | 164149.5 → 163668 | +0.615% / 12.370% / 2:2 |
| independent-long | 128 / 2048 | 185134182.5 → 36177708 | -80.378% / 6.404% / 9:0 | 185313101.5 → 36239032 | -80.367% / 6.368% / 9:0 |
| size-long-independent | 128 / 2048 | 193854641 → 37900389 | -80.345% / 7.757% / 9:0 | 192210721 → 37963684 | -80.164% / 7.711% / 9:0 |
| long-source-cap-miss | 256 / 1024 | 203976173.5 → 173425 | -99.916% / 3.757% / 9:0 | 203357049 → 203798 | -99.898% / 3.769% / 9:0 |
| long-cold-fill | 64 / 2048 | 146606005.5 → 276160 | -99.813% / 3.027% / 9:0 | 146641118.5 → 300655 | -99.796% / 3.097% / 9:0 |
| short-hot-1 | 32 / 131072 | 3945470.5 → 3679398 | -7.385% / 10.616% / 4:2 | 3986982.5 → 3721829 | -7.347% / 10.696% / 4:2 |
| short-hot-4 | 16 / 65536 | 3673517 → 3784054 | +6.814% / 7.073% / 1:5 | 3721081.5 → 3815216 | +7.301% / 6.947% / 1:5 |
| short-hot-16 | 8 / 32768 | 4960793.5 → 5075555 | +0.779% / 3.176% / 2:5 | 5022352.5 → 5115888 | +0.790% / 3.074% / 2:5 |
| short-hot-64 | 8 / 32768 | 17293849.5 → 18536197 | +6.272% / 6.425% / 0:6 | 17346045.5 → 18605533 | +6.220% / 6.349% / 0:6 |
| short-reverse-64 | 128 / 8192 | 2840720 → 2927612 | +0.048% / 1.870% / 3:4 | 2880050.5 → 2959777 | +0.283% / 5.137% / 3:4 |
| short-independent | 256 / 4096 | 545779 → 573946 | +4.952% / 17.837% / 0:4 | 566179 → 605793 | +4.626% / 16.789% / 1:3 |
| short-size-independent | 256 / 4096 | 497005.5 → 396306 | -21.658% / 16.712% / 7:2 | 527830 → 426910 | -19.724% / 13.421% / 6:2 |
| short-new-owner | 256 / 4096 | 909357 → 853955 | +3.626% / 9.398% / 1:4 | 943708.5 → 893515 | +3.317% / 9.542% / 1:4 |
| short-count-cap-miss | 512 / 2048 | 1670664.5 → 1730741 | -0.668% / 10.260% / 3:4 | 1714799 → 1764167 | -0.404% / 10.846% / 3:4 |
| short-cold-fill | 128 / 4096 | 661045.5 → 772438 | +15.348% / 11.430% / 2:6 | 711249 → 794905 | +4.352% / 13.764% / 2:5 |
| threshold-mixed | 128 / 2048 | 5782035 → 2917410 | -48.318% / 4.279% / 9:0 | 5831674.5 → 2954383 | -48.079% / 4.286% / 9:0 |

Primary measured target examples: reverse long late mismatch batch 144.323 → 0.188 ms wall, 142.866 → 0.240 ms handshake CPU; MRU long 308.126 → 0.169 ms wall, 308.177 → 0.195 ms CPU; equal-source different-size 193.855 → 37.900 ms wall, 192.211 → 37.964 ms CPU. All three win all nine paired groups. These are dramatic **fixture** speedups for intentionally long/prefix-heavy cases but do not establish the frequency of such lookups in an ordinary mounted extension.

### Memory snapshots

Median process PssAnon KiB at phase READY, TIMED, and DROPPED (sample points, not measured peaks; metadata/ID-sentinel fixture only):

| Case | READY A → B | TIMED A → B | DROPPED A → B |
|---|---:|---:|---:|
| reverse-long-late | 3752 → 3752 | 3752 → 3752 | 492 → 492 |
| reverse-long-early | 3752 → 3748 | 3752 → 3748 | 492 → 488 |
| mru-long | 3752 → 3752 | 3752 → 3752 | 492 → 492 |
| oldest-long | 3752 → 3752 | 3752 → 3752 | 492 → 492 |
| independent-long | 7020 → 7020 | 7020 → 7020 | 492 → 492 |
| size-long-independent | 7018 → 7020 | 7018 → 7020 | 490 → 492 |
| long-source-cap-miss | 5376 → 5376 | 5376 → 5376 | 1096 → 1096 |
| long-cold-fill | 3484 → 3484 | 3616 → 3616 | 352 → 352 |
| short-hot-1 | 448 → 448 | 448 → 448 | 316 → 316 |
| short-hot-4 | 444 → 444 | 444 → 444 | 312 → 312 |
| short-hot-16 | 460 → 456 | 460 → 456 | 328 → 324 |
| short-hot-64 | 536 → 536 | 536 → 536 | 404 → 404 |
| short-reverse-64 | 1288 → 1284 | 1288 → 1284 | 1288 → 1284 |
| short-independent | 776 → 776 | 776 → 776 | 780 → 780 |
| short-size-independent | 776 → 776 | 776 → 776 | 780 → 780 |
| short-new-owner | 772 → 772 | 964 → 964 | 964 → 964 |
| short-count-cap-miss | 4428 → 4428 | 4428 → 4428 | 4432 → 4432 |
| short-cold-fill | 230 → 232 | 494 → 496 | 494 → 496 |
| threshold-mixed | 1000 → 1000 | 1000 → 1000 | 1004 → 1004 |

No material memory improvement is evidenced. In particular the long reverse/MRU target preserves identical 3752 KiB at READY/TIMED, 492 KiB at DROPPED; the independent-long target retains 7020 KiB equally. Other small differences are within page sampling variation; cache charges and identities match. No allocation count inferred from these measurements.

## Ordinary controls and hold decision

The predeclared gate marked all three targets material and no ordinary case as formal adverse: the adverse rule required paired median >5%, >median A/A spread, and above both controls in at least seven of nine groups. That formal result does **not** prove absence of all ordinary cost:

* `short-hot-64`: paired wall +6.27%, CPU +6.22%; A/A 6.43%/6.35%; B exceeds both controls in 6/9, below both in 0/9. Directional risk unresolved.
* `short-hot-4`: paired CPU +7.30%, A/A 6.95%, above both 5/9; wall +6.81% with A/A 7.07%. Inconclusive.
* `short-cold-fill`: wall +15.35%, A/A 11.43%, above both 6/9; CPU +4.35%. Cold ordinary penalty not ruled out.
* `short-independent`: +4.95% wall/+4.63% CPU with broad A/A spread (17.84%/16.79%).
* Long early mismatch, independent long, source-cap miss, cold long and threshold-mixed show savings; oldest-long is effectively flat within control noise.

**Decision: isolated phase formal GO; product HOLD.** Do not count as an accepted patch or claim full application speedup; no follow-up retune or repeat was performed. Recommend independent predeclared ordinary-control confirmation, then actual representative mounted extension workload specifying new canvas resolver frequency and the native Desktop/GPUI current pinned gate, including pixel/aspect/DPI/scene-lease and eviction equivalence. If the ordinary penalty is confirmed or target workload uncommon, reject or redesign. No claims about FPS, GPU time, native Desktop PSS, or memory allocations. Actual source patch is standalone against the exact base, zero new dependencies; overlap with later unrelated source revisions is not assumed.
