# Monitor allocation accounting — provisional HOLD

Base TUI ce0fb189766649bf7780018b6e11c98e517b1fb9, packages/cli-rs/crates/plugin/src/contain/mod.rs pre e8b05418a31528a98a1693be96ad6a5f37f66df8 → 69c2206badee8374304d426b48dc69908bc2bb94, patch-id 58ee4072c92f82458944aa602b175c4583770bad. Independent source GO, forward and isolated reverse checks PASS. Product not applied; no native plugin/TUI integration or count.

Actual headless tool_stream: medium 200×60, 42 tool rows, 201 start/delta batches, unsampled 200 units/61,895 thread allocations/17,461,090 cumulative requested bytes; sampled every128: Monitor::account 3.3% allocation-stack share. Stream unsampled 22,507 units/137,300 allocations; sampled every256 Stats::close 2.5% allocation-stack share. Not CPU/byte shares or exact calls. Backtrace timing can change slow-frame frequency. Source one ID clone per outer accounted non-setup/dispose call; filtered Vec allocated when accumulated frame window has over-budget durations. Actual ordinary and sustained slow frequency unmeasured.

Candidate borrows ID only for slow.filter/tell (separate told RefCell, no callbacks) before dropping plugins; close counts the exact >limit predicate, state/told unchanged, collects/sorts only first report, exact upper median. Isolated exact old/new/id-only/count-only source, injected clock/frame and host ticking, 1/4 slots, 1/4/16 calls/slot, 17-byte IDs, warm512 frames. CPU6 System timing via schedstat/wall; heap measured separately with exact existing test allocator. Nine paired A/A+B brackets: median B/A against mean of two A; absolute ns/frame median of bracket reference and B, A/A median max/min. System20,000 frames/bracket, heap5,000; 216 rows each, exit0. Explicit first even upper median, backlog-first/same-ID reload exact strings in all variants; 416,076 observable state parity checks each run. Heap allocation/reallocation bytes are cumulative requests/frame, peak/kept only measured-region allocation, not PSS. First fixture-only E0308 kept isize mismatch corrected, prior log retained; clean final sequential links.

| Variant | Case | slots×calls | CPU ns/frame A→B | CPU B/A (wins) | wall B/A | A/A | alloc/frame A→B | requested B/frame A→B | peak A→B |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| id | ordinary | 1×1 | 503→549 | 0.682 (6/9) | 0.945 | 1.81 | 1.001→0.0008 | 17.0→0.0 | 57→57 B |
| count | ordinary | 1×1 | 604→592 | 0.973 (5/9) | 1.009 | 1.90 | 1.001→1.0008 | 17.0→17.0 | 57→57 B |
| both | ordinary | 1×1 | 403→400 | 0.672 (5/9) | 0.789 | 1.90 | 1.001→0.0008 | 17.0→0.0 | 57→57 B |
| id | ordinary | 4×4 | 4197→4279 | 0.931 (6/9) | 0.913 | 1.36 | 16.001→0.0008 | 272.0→0.0 | 57→57 B |
| count | ordinary | 4×4 | 2514→2400 | 1.197 (3/9) | 1.183 | 1.30 | 16.001→16.0008 | 272.0→272.0 | 57→57 B |
| both | ordinary | 4×4 | 3100→2610 | 0.860 (7/9) | 0.886 | 1.33 | 16.001→0.0008 | 272.0→0.0 | 57→57 B |
| id | ordinary | 4×16 | 14104→10388 | 0.852 (7/9) | 0.796 | 1.51 | 64.001→0.0008 | 1088.0→0.0 | 57→57 B |
| count | ordinary | 4×16 | 13503→15384 | 1.029 (4/9) | 0.921 | 1.39 | 64.001→64.0008 | 1088.0→1088.0 | 57→57 B |
| both | ordinary | 4×16 | 18560→10184 | 0.673 (9/9) | 0.671 | 1.36 | 64.001→0.0008 | 1088.0→0.0 | 58→58 B |
| id | boundary | 4×4 | 5157→3819 | 0.800 (7/9) | 0.769 | 1.48 | 16.001→0.0008 | 272.0→0.0 | 58→58 B |
| count | boundary | 4×4 | 4701→4627 | 0.997 (5/9) | 1.014 | 1.15 | 16.001→16.0008 | 272.0→272.0 | 58→58 B |
| both | boundary | 4×4 | 4081→3602 | 0.903 (7/9) | 0.896 | 1.36 | 16.001→0.0008 | 272.0→0.0 | 58→58 B |
| id | few-over | 4×4 | 3855→3404 | 0.900 (6/9) | 0.842 | 1.16 | 24.001→8.0008 | 1040.0→768.0 | 128→128 B |
| count | few-over | 4×4 | 3506→2807 | 0.860 (7/9) | 0.859 | 1.13 | 24.001→16.0008 | 1040.0→272.0 | 128→58 B |
| both | few-over | 4×4 | 3700→2400 | 0.649 (8/9) | 0.648 | 1.18 | 24.001→0.0008 | 1040.0→0.0 | 128→58 B |
| id | slow-mixed | 4×4 | 4800→4199 | 0.927 (7/9) | 0.933 | 1.07 | 36.001→20.0008 | 8208.0→7936.0 | 1024→1024 B |
| count | slow-mixed | 4×4 | 4842→2800 | 0.675 (9/9) | 0.612 | 1.24 | 36.001→16.0008 | 8208.0→272.0 | 1024→58 B |
| both | slow-mixed | 4×4 | 4201→2591 | 0.595 (9/9) | 0.588 | 1.33 | 36.001→0.0008 | 8208.0→0.0 | 1024→58 B |
| id | slow-dense | 4×4 | 5702→4657 | 0.797 (7/9) | 0.786 | 1.19 | 40.001→24.0008 | 16400.0→16128.0 | 2048→2048 B |
| count | slow-dense | 4×4 | 4998→2600 | 0.519 (9/9) | 0.508 | 1.15 | 40.001→16.0008 | 16400.0→272.0 | 2048→58 B |
| both | slow-dense | 4×4 | 5200→2196 | 0.390 (9/9) | 0.401 | 1.31 | 40.001→0.0008 | 16400.0→0.0 | 2048→58 B |
| id | slow-dense | 4×16 | 11289→12192 | 0.959 (6/9) | 0.901 | 1.18 | 88.001→24.0008 | 17216.0→16128.0 | 2048→2048 B |
| count | slow-dense | 4×16 | 12477→8409 | 0.721 (6/9) | 0.703 | 1.22 | 88.001→64.0008 | 17216.0→1088.0 | 2048→59 B |
| both | slow-dense | 4×16 | 15340→7621 | 0.538 (8/9) | 0.540 | 1.48 | 88.001→0.0008 | 17216.0→0.0 | 2048→59 B |

## Targeted repeat: ordinary only

100,000 frames/bracket, exact System full parity; 36 complete selected ordinary count/both brackets then intentionally stopped unrelated remaining cases (SIGTERM -15, completed selected cases passed).

| Variant | slots×calls | CPU ns/frame A→B | CPU B/A (wins) | wall B/A | A/A |
|---|---:|---:|---:|---:|---:|
| count | 1×1 | 516→537 | 1.112 (3/9) | 1.110 | 1.35 |
| both | 1×1 | 617→640 | 0.909 (8/9) | 0.965 | 1.48 |
| count | 4×4 | 2958→3195 | 1.111 (4/9) | 1.114 | 1.24 |
| both | 4×4 | 2599→2524 | 0.883 (7/9) | 0.886 | 1.09 |

## Decision

HOLD. Clear churn reduction and isolated slow-accounting CPU effect, but only ~0–8 µs/frame in injected monitor (not real plugin callback/render CPU); dense measured peak ~2 KiB and kept zero. Count-only ordinary repeat ~11% CPU/wall ratio increase amid A/A1.24–1.35; no independent no-regression verdict. Combined ordinary no stable loss but actual workload impact unknown; sustained real slow frequency not proven. No source patch apply/native acceptance/count without meaningful integrated workload evidence; this report records the negative result only. No PSS/FPS/app speed claim.

## Exact SHA256 evidence

- candidate.patch: a2dff06bb956db98aec1e4ae024e60bc4b2d67a4dd2748635556021c1b202a1b
- fixture.rs: 6e0db936bed53acbdef18ecd5c41aced01173bff90d5484bdee8df23056c5466
- before.rs: 7907e3b9ae79e24cfe7644a97488292f3e4aebfbae11199a8009f580766107aa
- after.rs: f05784ff52b8dbf30592cd0d0b3edec0a41028e758981efd2f51eae92c2649d1
- id_only.rs: e04b46577526dc86fad3908c581a5108df928a233561d21f27b050fc0043c23a
- count_only.rs: cf75d8c0e185a51985e551f41a4a628e7b860e763df3f7e48fd8abc331019b07
- heap.rs: fbd14c91a189e6e0711fcbcf3f2ec0e2c810c03da5be926a4fd8cf8639fb60b8
- monitor-system: caaae81b9d1bf55dc33d91f8dc0a6976e6ed4f78a8d5d1c12512e1acfe84f618
- monitor-heap: 2f42c5d69a6cdb6afdacb1f0c39a09a6fe4e6a6c5f4e2c647401724e9d3035eb
- build-system.log: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
- build-heap.log: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
- build-heap-before-fixture-type-fix.log: 71158a5a48befcbff097199a2545f6de06bc21524e29ef6e4a966f761e25a317
- system.csv: 624051f0db921892840d05505e037e1bd6079e2d44aa069278b83fa4a209dc46
- heap.csv: 5f69b1029a6da9bbf99f421d4b61421a8ed08e63ce7d161075370c8bc39476ef
- ordinary-long-repeat.csv: ff5f13f43df42f0a8368587faaf469f06d8426d1ecbda230ceef7a7dc7862270
- system-parity.log: c341cfd6b182052e6f62e782ece29c8f7e75d015436c948b15aba0df636c38b6
- heap-parity.log: c341cfd6b182052e6f62e782ece29c8f7e75d015436c948b15aba0df636c38b6
- ordinary-long-repeat-parity.log: c341cfd6b182052e6f62e782ece29c8f7e75d015436c948b15aba0df636c38b6
