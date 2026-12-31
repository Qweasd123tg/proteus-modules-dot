# TUI Open ranking V2 — HOLD (07:10 UTC)

Actual Proteus-tui proteus HEAD ce0fb189766649bf7780018b6e11c98e517b1fb9. Current accepted cumulative TUI open.rs equals upstream blob0edb6f6d5e24ef7c240bc3b167238a6a5c2d5715, post31e9518eef5f85825b2a455c19413cf1c17e6004; patch-id e43fe774a4f2c9a29c6fb4a64847f8b59b51a6e1. Exact patch SHA27625cc0... unchanged, apply-check actual current PASS (never applied). Original reverse-proof preserved. AGENTS packages/cli-rs read. No stale baseline, product edit, pins, Forge, Cargo, native TUI test, publication or acceptance. Independent source peer GO only.

V1 prior HOLD showed ordinary cold 0/10 loaded rows with 50 replies regressed. V2 retains original one-set rank path when loaded iterator's physical slot upper bound unknown or <= reply+matched count; otherwise loaded rows in original store order, only eligible reply IDs enter set after checking exact eligible cached-row priority. The Store uniqueness/immutable read and filter-before-dedup invariants were audited. Exact match still overrides child/archive for every input source by ID and comes last; cached eligible wins, ineligible cached doesn't shadow an eligible reply; equal timestamps, total_cmp, attention, tabs/current query/recent mode preserve prior output. No retained index. Slot upper is physical slot count here, not exact loaded info cardinality: status-only/free rows can misclassify a workload into sparse branch.

Isolated exact source-linked actual Store Rust1.100.1 -O (CPU8; no Cargo; optimized Store rlib47cecbfeea9bc2efcd575c9d7b50b8f11db36215ab6d782f5ba6895583df501a already built, actual cumulative Store source except unused has_waiting_requests method from separate HOLD; neither ranking arm calls it; pinned API deps reused native cache). Exact checked candidate source extracted, old rank source, actual Data fixture, synthetic isolated Memory transport. 1408 ranked pointer+mark sequence comparisons PASSED including generated mixed archived/child and duplicate replies, direct exact override, real permission/form/global events, status-only slots, +/-zero/NaN/inf, tabs/current, query and recents. Not whole-app runtime or PSS/FPS measurement. Link succeeded (same-image linked binary). 24 scenarios x9 brackets =216 complete data rows; same-image CPU8 thread schedstat and elapsed wall ns per rank. Even ABA, odd BAA execution; B/mean(A,A2) paired medians, not ratio of aggregate medians; independent A/A minima quantify high host noise. Synthetic actual Store workloads (not established typical user history sizes). No source mutation during run.

## Gate result: reject V2

Large pending overlap n10,000 B/AA CPU .261 no-query and .478 query, wall .264/.478, all9 wins; ordinary n10,000 .439 CPU/.441 wall all9; n1,000 ordinary .549/.549 all9. n10 ordinary no-query old path 1.070 CPU/1.088 wall, 2/9 wins, suspicious amidst high A/A. Threshold controls 49/50 fallback mostly neutral, n51 sparse .861/.704. **Decisive adverse control: zero loaded session infos, 256 status-only slots, 50 replies, physical upper=256, sparse branch: CPU paired 1.303, wall 1.426, 0/9 CPU wins, A/A minimum .529.** State::set_status legitimately creates metadata-free entries. This is precisely the flaw in physical-slot guard. New extra Store lookup per reply is unnecessary in that case, even though semantic parity holds. V2 fails strict ordinary/sparse-control no-regression bar; don't tune further just to force acceptance. No native gate or patch count. Absolute ratios and host noise specific to linked fixture.

## Raw evidence
- candidate.patch: 27625cc0c0e6f63e142a51031ed818df5515717e341443558e7a1a945f192630
- linked.rs: cdac3bc51687429efc43de1823cb0d785625b1648427f51ad5899d53351dafe1
- linked: d197b7e9a30a8ac8dcd7decf4a2ea3115250b50a546cd1b84df0cf9a5c8f535f
- build.py: 1dae5bfcf46498dc63a2091c64f6a9285b91f8c3e73ae5df036fc9ccdd1b0731
- bench-v2.csv: d641b8529b65c9115acfb8beb0c8f1bfa591b9aee495571b7d1ea01f9c57636f
- parity-v2.log: 3c6d481f4b1f59738f3421fbb07f9c3f562c7d3654dc1c7d482005e9ce5b07d8
- build-v2.log: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
- reverse-proof.log: b0458fd3024d7865ff54cb7c96eb219730932330d0a34f88c705dfe16c5e35f6
- summary-v2.txt: 91c09c304236c28876ba360f7c0069d16c5814a60af7e4bccb77f642d6899bc0

Full table: summary-v2.txt. Raw CSV column order: loaded,mixed,query,overlap,asks,placeholders,no_reply,upper,reply_count,k,CPU_A,CPU_B,CPU_A2,wall_A,wall_B,wall_A2.
