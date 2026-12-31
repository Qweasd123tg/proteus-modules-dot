# Desktop disclosure prune V2 — HOLD, not counted (final)

Independent refinement of the V1 HOLD (see `../v1/REPORT.md`, SHA1901d80c3ad3e42b139d19d56482bd06e1d894c9c4d28e5af1383b077a9ac724). Current cumulative Desktop640c `640c101dd84a7333fa5d7c69e92f236d7501d243` only `src/ui/motion/disclosure.rs` pre7a23a62a8a59958728650ebd5da6b82a680f2938→2efb5cf44e06b29af0e426b06c5a870ff64986f4, patch-ide7dae89dd2eab621370c38ca240c0e480583588a. Exact apply/reverse checks and double peer source GO. No native Cargo/app apply or dependency/pin/branch change. Not combined with independently held running-owner scan. Distinct isolated native test-only patch unchanged, not built/run. Actual Core608f pin has commit cap1000 rows/512KiB; Git extension worktree page40. `DiffView::fold_all` actual source with range batching, exact pinned Tween/ease/record_toggle/settle/SharedString/EntityId, window-global and deterministic sample/start clock adapter only. This is phase-local fixed-clock work, not a native displayed-screen speed, FPS, PSS or whole-app claim.

V2 `len>=16` outlined bulk route; small literal original retain/insert/from/false, no min bound maintenance. Policy clear resets certificate; first broad retain establishes min via max survivor age, shrink below16 resets unknown, replacing/inserting updates only known min; backward time/checked_sub conservative. Map contents and capacity exact. Expected first16 small predicates120 + first broad scan16 = 136, remaining fresh entries skip; no arbitrary threshold extrapolation, actual 15/16/17 controls included. Both separate fixtures PASS **51,224** exact snapshots. CPU5 Rust1.100.1 -O codegen-units=1; separately linked System timing with no instrumented counters; Counting exact scan/predicate operations, not allocation bytes or CPU.

|Scenario|Entries|Events|Old scans|New scans|Old predicates|New predicates|
|---|---:|---:|---:|---:|---:|---:|
|one-empty|1|1|1|1|0|0|
|one-active|1|2|2|2|1|1|
|one-expired|1|2|2|2|1|1|
|one-reduced|1|1|1|1|0|0|
|fresh-fifteen|15|15|15|15|105|105|
|fresh-sixteen|16|16|16|16|120|120|
|fresh-seventeen|17|17|17|17|136|136|
|fresh-forty|40|40|40|17|780|136|
|forty-reverse|40|80|80|17|2380|136|
|forty-cross|40|80|80|56|2419|1735|
|fresh-thousand|1000|1000|1000|17|499500|136|
|thousand-reverse|1000|2000|2000|17|1499500|136|
|thousand-cross|1000|2000|2000|1016|1500499|1000135|

Fresh/reverse final len40 cap56 and len1000 cap1792 exact. Cross staggered expiry len41/1001, hash-seed-dependent capacity (System56/1746, Counting56/1718) equal A/B, no extra retained entries. Ordinary one map len1 cap3; reduced len0 cap0. Threshold len15/16/17 cap28.

System timing: 9 A/B/A and B/A/A brackets; per trial old=(A1+A2)/2. Absolute μs per whole batch incl map setup/destruction; paired median B/old−1, wins and A/A noise. CPU /proc/thread-self/schedstat has coarse sampling ticks (one zero value in 1000 reversal, wall independently measured); separate median ratio can differ from paired ratio.

|Scenario|Metric|Events/batch|Old μs|New μs|Paired %|Wins/9|A/A abs median %|Range %|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|one-empty|CPU|1|0.202|0.200|+16.57|2/9|22.11|-40.4..+58.2|
|one-empty|wall|1|0.223|0.191|+23.22|1/9|21.55|-30.2..+33.7|
|one-active|CPU|2|0.234|0.267|+23.09|1/9|17.03|-17.6..+44.5|
|one-active|wall|2|0.231|0.276|+27.09|1/9|11.30|-0.1..+47.6|
|one-expired|CPU|2|0.183|0.201|+27.07|2/9|23.23|-19.7..+40.3|
|one-expired|wall|2|0.181|0.209|+17.71|3/9|19.33|-10.3..+54.9|
|one-reduced|CPU|1|0.040|0.060|+47.71|3/9|15.22|-20.2..+101.1|
|one-reduced|wall|1|0.044|0.059|+21.96|2/9|11.92|-15.0..+46.4|
|fresh-fifteen|CPU|15|3.447|3.340|+3.00|3/9|12.13|-14.4..+49.4|
|fresh-fifteen|wall|15|3.512|3.390|+4.45|3/9|14.71|-8.2..+67.0|
|fresh-sixteen|CPU|16|3.444|3.778|+5.88|2/9|9.63|-15.8..+31.6|
|fresh-sixteen|wall|16|3.491|3.700|+4.50|1/9|15.11|-12.9..+19.8|
|fresh-seventeen|CPU|17|3.896|3.777|-5.47|6/9|9.09|-21.1..+29.9|
|fresh-seventeen|wall|17|3.840|3.851|-0.96|6/9|7.91|-22.1..+27.3|
|fresh-forty|CPU|40|13.499|8.998|-33.36|9/9|11.78|-50.9..-11.1|
|fresh-forty|wall|40|13.481|8.829|-35.73|9/9|11.01|-50.2..-14.0|
|forty-reverse|CPU|80|40.857|15.617|-60.65|9/9|8.87|-67.8..-36.2|
|forty-reverse|wall|80|40.721|15.394|-58.73|9/9|10.03|-67.8..-35.2|
|forty-cross|CPU|80|39.333|35.853|-12.95|8/9|30.50|-25.8..+4.4|
|forty-cross|wall|80|39.050|35.749|-11.65|8/9|25.49|-26.0..+3.2|
|fresh-thousand|CPU|1000|6839.905|333.452|-95.47|9/9|22.43|-97.9..-75.3|
|fresh-thousand|wall|1000|6815.814|316.308|-95.23|9/9|23.11|-96.8..-75.1|
|thousand-reverse|CPU|2000|17167.131|335.148|-98.06|9/9|8.78|-100.0..-92.5|
|thousand-reverse|wall|2000|17131.056|488.682|-97.40|9/9|7.92|-97.9..-94.4|
|thousand-cross|CPU|2000|16836.304|13332.527|-28.02|8/9|9.48|-45.9..+19.7|
|thousand-cross|wall|2000|16779.483|13398.194|-28.12|8/9|11.14|-45.9..+19.6|

**Final decision HOLD:** broad first1000 ~6.84ms→0.333ms CPU, reverse17.167→0.335ms; wall 6.816→0.316ms and 17.131→0.489ms, 9/9 wins. 40 fresh/reverse robust, cross 1000 improved. However one-active CPU234→267ns / wall231→276ns (paired+23/+27%), one-expired CPU183→201ns / wall181→209ns, reduced CPU40→60ns / wall44→59ns. Despite identical small algorithm / predicate counts, ordinary phase regressions remain material under strict requested bar, absolute tiny. V2 rejected. No further tuning under coordinator directive; preserve useful independent evidence only. No native product acceptance or numbered patch.

## Hashes
- `candidate.patch` `fa1989bc65a400f9972dff73231d355b6be5aac98234864afbc6307464a9431d`
- `native-fixture.patch` `14ddc6f0899ffb2e8493e5b000ba00f6634cb054451173462f6558b2db10329e`
- `fixture.rs` `1714bba4246474b29e6f780fc63794168646b67308657e9e69cb25e0f3003e8c`
- `old_phase.rs` `c12bb1c1f1b1828c872399121ae1e6942a043300c349cc746b33e4ffa57c26f1`
- `new_phase.rs` `5a6e377d58cc5ba7868461a3bce269a407d3c7a3792f669cf1fb7211b45644c1`
- `build.sh` `f0118d6d266a418150f87ff8ae7ea40b5498c41932750106e3f41a61c10ffa3b`
- `fixture-system` `2f2b0e833ca9ca38b080579a1f7e3fc48cbb84de7c63988834abae39498e5ae5`
- `fixture-counting` `ce419778285c8e11e4460f6b470b2028f74a4b0d7d522ca224ef63dab8603c82`
- `build-system.log` `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `build-counting.log` `abeb92631a2877c8984b23ca56b716272d78c9793ede50d7dd0e89cde643010f`
- `system.log` `0191e9750358712462ade1c056b33567f19d04c02a180c71ab1e277d72530f52`
- `counting.log` `75427fb4e0e88b861bc5cee9ab3a456e6acb136ad68db28d4c4db2a9da9c7d54`
