# GPUI immutable layer sort-workspace retirement V1.3: HOLD

**Decision:** reject this unconditional-retirement family. Exact retained requested scratch bytes decrease in the intended large immutable-owner scenario, but several ordinary transitions incur stable CPU/wall regressions, and two-owner monochrome/subpixel controls also leave substantially more anonymous pages after all owners are dropped. Do not count or apply this patch. No native application/GPU/FPS gate was reached. No size threshold refinement is queued.

## Exact identities and scope

- Desktop baseline `0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6`.
- Candidate SHA-256 `665ca90e2c77c0ca328eef990a2351b84e63a97186e4c2a8dd2c4f8965d0ae84`, patch-id `81b23628a314a44d866060eaa1fd0c5c456f751f`; two strict source hunks. Product path `vendor/gpui-fast/src/fast/layers/scene.rs` e82467241faee69750297a8453c231d0da6c9f6c → 431a8134b10912b3a5b0f6aaa7c8c69942de2a9e. Test-only path `vendor/gpui-fast/src/fast/scene.rs` 4815bd27cc081e797c111f29230265da99237218 → b9dd9beb2336e46078bf4cd874c7d7b24a594891.
- Fixture V1.2 `e19bc73bdf2b1d6f8386b9a447ee81f618559275a8b3bea356cf2c2385307e19` (44,128 B). Real typed primitive fields, exact sorter/gather and old/new LayerContent conversion; reduced Scene host, opaque fixture PathTiles, already-projected flat records. Not full GPUI Scene insertion, rounded compilation, rasterized pixels, actual scroll-layer policy, application PSS or FPS.
- Source receipt `1d0140118d7dfd1b992f45a71470e69a059fe5d4d0422899b09205b655c667ae` (34 files), vendor receipt `a327ea7d92fea8b99b349987eb30a002c996a23ce5397587316be34e3dbed3ff` (7 exact Desktop-lock archives, 1,602 files/42,373,096 B). Actual pinned rustix Linux raw backend; metadata-only errno/libc std; compiled effective root + rustix + bitflags + linux-raw-sys. Root release opt-level=s, private offline Cargo, six clean link/diagnostic steps.
- Additive continuous-critical guard V1.3 phase `c042533396386146115f30a6d4dfb339659bccea88b4941d68514783fa14eca6`, runner `059695b43c43baab592a6a5a0a06a2807757b5e7ca1b8461de1ce15536c4e4a5`. Unchanged V1.2 source/vendor stage.
- Fresh ELF `4fb95881bc0f2bc2f25602c2f4f2cb458357f8382121bcedd5fc7239137cb266` (542,192 B), build receipt `343ef5dab4c41e58e479c04010a7161d4cd7dab30c7fb136882846f0988f3bd5`. All 34 source files, 12 build logs and 8 artifact files independently rehashed. Actual disassembly: old unique freeze 0x23522 directly calls Rc::new at 0x2352a; new unique branch 0x234fd → 0x2c3f4 calls SortScratch drop glue 0x23852 at 0x2c405, initializes twelve empty Vecs, then creates Rc at 0x2c4d0. New Shared arm 0x234e0 bypasses this drop; new function has a larger stack frame and the unique arm copies the 528-byte reduced Scene. This is compiler-output analysis only.

### Why the hypothesis was reasonable

LayerContent::from(Scene) permanently freezes a unique scene into private immutable Rc ownership. Actual direct natural scroll-div repaint finishes a translated/overlay scene and stores it in the layer record; actual rounded clip compiler finishes each child and freezes it. Mutable root Scene::clear is a separate reuse path. The sorter gathers wide primitive records into a second vector, swaps vectors, and retains the old vector plus permutation keys/counts. A frozen scene has no future sorting authority, so the scratch allocations are dead there. Existing #0361 already releases old noncopy owners while preserving mutable-root scratch allocations; this experiment instead attempted unconditional retirement at the unique freeze boundary.

The actual conditional producer is Desktop Settings natural vertical scroll Div with model rows and GPUI default scroll-layer promotion/overscan (up to five viewports), or rounded clipped CodeBlock Shell. Occurrence and actual glyph counts are unmeasured. No new cache/ABI/pin or app-main mutation.

## Actual measurement

`results-v1-3/receipt.json` SHA-256 `00bb54ae0fc1d04ce0335a4882d1ae3135c2a564ef142453307e63161ab396fb`, status complete. Independently verified all 2,002 raw files/hashes, all 1,001 fresh process records (513 timing + 486 memory + list/parity), no live descendants or signals, CPU affinity 5, exact 19 parity cases and owner controls. Layout recorded: mono 112 B, subpixel 112 B, poly 96 B, Quad 160 B, PaintOperation 160 B, SortScratch 288 B, LayerContent 16 B. Reduced fixture sizes are not full native Scene sizes.

Every case uses nine paired A0/B/A1, B/A1/A0, A1/A0/B triples (three each). A0/A1 are baseline, B candidate, same ELF, separate fresh process per row. Timing covers projected record construction, actual sorting, immutable freeze, held read and retirement, not only the relocated deallocation. Medians below are absolute A=(A0+A1)/2 and B nanoseconds per complete drive. Paired percentage is median of B/A; AA is median |A1−A0|/A. “Above” is B slower than both baseline arms in that triplet.

| Case | CPU A ns | CPU B ns | CPU paired | CPU AA | CPU above | Wall paired | Wall AA | Wall above |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 126.28 | 170.30 | +33.94% | 4.62% | 9/9 | +33.64% | 4.56% | 9/9 |
| single | 191.39 | 219.83 | +13.66% | 4.63% | 7/9 | +13.67% | 4.73% | 7/9 |
| mono12-sorted | 758.73 | 723.94 | -3.12% | 12.70% | 1/9 | -3.16% | 12.54% | 1/9 |
| mono12-mixed | 884.14 | 912.01 | +2.37% | 7.15% | 5/9 | +2.38% | 7.22% | 5/9 |
| mono64-sorted | 2645.29 | 2640.95 | -0.29% | 6.22% | 2/9 | -0.59% | 6.29% | 2/9 |
| mono64-mixed | 3456.47 | 3267.53 | -6.78% | 6.06% | 2/9 | -6.57% | 6.00% | 2/9 |
| mono512-mixed | 32169.84 | 26041.15 | -19.62% | 10.30% | 0/9 | -19.64% | 10.29% | 0/9 |
| mono4096-sorted | 328224.21 | 251973.33 | -24.14% | 3.65% | 0/9 | -24.15% | 3.67% | 0/9 |
| mono4096-single-owner | 396871.42 | 409575.48 | +4.59% | 2.51% | 6/9 | +4.39% | 2.52% | 6/9 |
| mono4096-mixed | 290654.72 | 288924.99 | -0.60% | 4.99% | 4/9 | -0.59% | 4.99% | 4/9 |
| mono4096-held8-stress | 455048.47 | 342200.47 | -26.87% | 6.59% | 0/9 | -26.85% | 6.51% | 0/9 |
| subpixel4096-mixed | 299939.77 | 283181.41 | -4.48% | 5.96% | 4/9 | -4.49% | 5.89% | 4/9 |
| poly128-mixed | 6089.11 | 5706.68 | -3.83% | 3.09% | 1/9 | -3.87% | 3.09% | 1/9 |
| poly128-wide-stress | 6528.02 | 6380.38 | -2.26% | 2.82% | 3/9 | -2.29% | 2.90% | 3/9 |
| mixed4096 | 323786.08 | 302166.79 | -5.18% | 12.10% | 1/9 | -5.15% | 12.13% | 1/9 |
| mixed4096-sparse-stress | 356347.30 | 340178.33 | -2.07% | 3.03% | 2/9 | -2.06% | 3.02% | 2/9 |
| path2-owner-control | 356.00 | 404.28 | +11.83% | 4.54% | 9/9 | +11.89% | 4.42% | 9/9 |
| root4096-recycle | 190770.06 | 191055.83 | -1.08% | 4.99% | 3/9 | -1.50% | 5.37% | 3/9 |
| shared4096-owner | 287435.67 | 278596.63 | -1.48% | 7.73% | 2/9 | -1.47% | 7.74% | 2/9 |

### Decisive non-regression failures

- Empty: 126.28 → 170.30 ns, +33.94% paired CPU, +33.64% wall, 9/9 slower than both, AA only 4.62% CPU. No scratch existed to release.
- Single: 191.39 → 219.83 ns, +13.66% CPU, +13.67% wall, 7/9 slower than both, AA 4.63%.
- Two-path owner fixture: 356.00 → 404.28 ns, +11.83% CPU, +11.89% wall, 9/9 slower than both, AA 4.54%; no measurable anonymous-page benefit.
- One large mono owner: 396.87 → 409.58 µs, +4.59% paired CPU (+4.39% wall), CPU AA 2.51%, 6/9 above both. Target warning, even without the decisive ordinary losses.
- Two large mono owners: −0.60% CPU inside AA 4.99%; shared and mutable-root controls within noise. The eight-distinct-owner stress case has CPU −26.87% but is not a verified Desktop workload frequency.

## Fresh-process memory (KiB)

Each memory case has nine balanced fresh-process triples. Requested scratch capacity is exact in bytes across the specified number of **distinct** held scene owners; a cloned LayerContent does not multiply these bytes. Pss_Anon is sampled before source allocation, while final owners are all held, and after dropping all final owners. Reported held/after values are origin-normalized differences from each process's before value. HWM is the maximum of the three observed VmHWM readings, normalized to the before value; kernel HWM covers the whole fixture process including setup and samples and may mask a phase peak. No monotonicity assumed in accounting. Medians are A/B per arm; parenthesized delta is the paired median B−mean(A0,A1), so subtraction of rounded medians need not match it.

| Case | Held distinct owners | Requested scratch bytes A→B | Anon held Δ A→B (paired) | Anon after drop Δ A→B (paired) | Observed HWM Δ A→B (paired) |
|---|---:|---:|---:|---:|---:|
| empty | 1 | 0→0 | 4→4 (+0) | 8→8 (+0) | 8→20 (+6) |
| single | 1 | 0→0 | 4→4 (+0) | 8→8 (+0) | 10→4 (-4) |
| mono12-sorted | 1 | 96→0 | 12→12 (+0) | 12→12 (+0) | 14→24 (+6) |
| mono12-mixed | 1 | 1888→0 | 12→12 (+0) | 16→12 (-4) | 12→8 (-4) |
| mono64-sorted | 2 | 1024→0 | 48→48 (+0) | 48→48 (+0) | 44→44 (+0) |
| mono64-mixed | 2 | 15360→0 | 64→56 (-8) | 64→56 (-8) | 70→52 (-8) |
| mono512-mixed | 2 | 122880→0 | 452→384 (-68) | 436→136 (-300) | 450→384 (-68) |
| mono4096-sorted | 2 | 65536→0 | 2360→2328 (-32) | 168→136 (-32) | 2356→2324 (-32) |
| mono4096-single-owner | 1 | 508416→0 | 1680→1228 (-452) | 132→132 (+0) | 1682→1576 (-116) |
| mono4096-mixed | 2 | 1016832→0 | 3280→2880 (-400) | 184→1140 (+956) | 3284→2876 (-400) |
| mono4096-held8-stress | 8 | 4067328→0 | 12868→9576 (-3292) | 484→164 (-320) | 12874→9580 (-3294) |
| subpixel4096-mixed | 2 | 1016832→0 | 3280→2880 (-400) | 184→1140 (+956) | 3284→2876 (-404) |
| poly128-mixed | 2 | 26624→0 | 112→92 (-20) | 112→92 (-20) | 116→88 (-24) |
| poly128-wide-stress | 2 | 30720→0 | 118→96 (-22) | 118→96 (-22) | 122→92 (-30) |
| mixed4096 | 2 | 1623728→0 | 3688→3196 (-492) | 472→288 (-184) | 3686→3192 (-494) |
| mixed4096-sparse-stress | 2 | 1671176→0 | 3692→3200 (-492) | 476→292 (-184) | 3694→3196 (-494) |
| path2-owner-control | 1 | 608→0 | 4→4 (+0) | 8→8 (+0) | 12→4 (+0) |
| shared4096-owner | 2 | 1016832→1016832 | 3280→3280 (+0) | 184→184 (+0) | 3276→3276 (+0) |

Large mono one-owner exact scratch capacity 508,416 → 0 B; held anonymous delta 1,680 → 1,228 KiB (−452 paired), observed HWM delta 1,682 → 1,576 KiB (−116 paired). Two distinct mono/subpixel owners each remove 508,416 B requested scratch, but measured held anonymous delta is 3,280 → 2,880 KiB (−400 paired), less than the requested 1,016,832 B. Mixed 4,096 source records remove 811,864 B per owner, held anonymous delta 3,688 → 3,196 KiB (−492 paired). Eight distinct mono owners are stress only, held anonymous delta 12,868 → 9,576 KiB (−3,292 paired).

**Additional late-memory rejection:** after both distinct owners have been dropped, two-owner mono and subpixel each leave anonymous delta 184 → 1,140 KiB, +956 KiB paired, all 9/9 B above both A, AA 0 KiB. This is retained process mapping/accounting after logical owners have died, not evidence of live Scene references or a leak; exact ownership proof alone does not guarantee allocator page reclamation. The cause is not established. A simple large-key threshold would not address this adverse target-adjacent post-drop result, so do not retune the unconditional-free-at-freeze family. A separate reusable workspace architecture would require fresh independent phase and late allocator controls.

## Reproduction and disposition

Exact candidate, fixture source, authenticated dependency closure, source/vendor/build receipts, compiler diagnostics and all run logs are separate evidence. Relative run evidence paths: `results-v1-3/list.log`, `parity.log`, `time-CASE-PAIR-ARM.log`, `mem-CASE-PAIR-ARM.log`, corresponding stderr, and `receipt.json`. Build phase `build-receipt.json`, `Cargo.lock`, `metadata.json`, `tree.log`, `build.jsonl`, `symbols.txt`, `disassembly.txt`. The independently reconstructed compact derivative summary is 38832 B, SHA-256 `b14f35ece1e023c5a8060667cd02c62b8e2997a9edb7961995f21a5909aa1920` (19 rows including all paired CPU/wall ratios and memory statistics, not a replacement for raw logs).

Native product test source exists but was not executed. No source patch is accepted from this experiment, no full app/file/device/FPS improvement is claimed, and no reproduction needs a change to source pins, vendor manifests or application branches. Preserve failed evidence as docs-only HOLD; move to a distinct ownership mechanism rather than search for an ad hoc threshold.
