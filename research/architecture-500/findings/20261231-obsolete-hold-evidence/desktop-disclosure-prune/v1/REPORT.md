# Desktop disclosure prune V1 — HOLD, not counted

Actual cumulative Desktop640c base `640c101dd84a7333fa5d7c69e92f236d7501d243`, `src/ui/motion/disclosure.rs` pre7a23a62a8a59958728650ebd5da6b82a680f2938→4a20a71b2074871c727c2cdb890c8ffa8d808f7a, patch-id350765fbc63a26405f82372767627ce29c8faea6. Exact forward/reverse checked and independent source peer GO. No product/cumulative branch or dependency change. Actual Core608f local pin caps commit file metadata1000 and patch512KiB (`workspace.rs17–18`, show.rs346,388); worktree Git extension changes.rs13 FILES40. Desktop DiffView fold_all (button682–698→612–630→change_disclosure581–597), actual source `disclosure_ranges` extracted. Embedded natural Tree separate potential producer, virtualized non-natural does not animate. Uniform SLOW260ms `vendor/proteus-ui/motion.rs`, exact original `record_toggle` and `settle`, actual easing, pinned SharedString/slotmap EntityId. Fixture only injects stable timestamp and window-global adapter, not actual UI render/timer/window owner/app. Native DiffView test-only candidate separate, not built/run. No FPS/PSS/RSS claim.

Both independent System and operation-count binaries PASS 51,212 exact snapshots (keys, len, capacity, from, open, owner, start, reveal, running, motion, ranges). System no counting instrumentation. CPU5 fixed, official Rust1.100.1 -O codegen-units=1. Both linked separately and sequentially. Count returns exact scans and value predicates, not CPU or native scene calls.

|Scenario|Entries|Events|Old scans|New scans|Old predicates|New predicates|
|---|---:|---:|---:|---:|---:|---:|
|one-empty|1|1|1|0|0|0|
|one-active|1|2|2|0|1|0|
|one-expired|1|2|2|1|1|1|
|one-reduced|1|1|1|0|0|0|
|fresh-forty|40|40|40|0|780|0|
|forty-reverse|40|80|80|0|2380|0|
|forty-cross|40|80|80|39|2419|1599|
|fresh-thousand|1000|1000|1000|0|499500|0|
|thousand-reverse|1000|2000|2000|0|1499500|0|
|thousand-cross|1000|2000|2000|999|1500499|999999|

Fresh/reverse final len40 cap56, len1000 cap1792 exactly unchanged. Cross expiry leaves len41/1001, cap hash-seed-dependent from normal tombstones (System47/1721, Counting56/1740), A/B equal within each paired image. Ordinary one/empty map len1 cap3 unchanged; reduced len0 cap0.

System timing: 9 A/B/A and B/A/A brackets, CPU /proc/thread-self/schedstat, wall Instant. Separate bracket old=(A1+A2)/2 per trial. Absolute μs per whole batch (including map allocation and destruction), paired median B/old−1, wins and A/A variability.

|Scenario|Metric|Events/batch|Old μs|New μs|Paired %|Wins/9|A/A abs median %|Range %|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|one-empty|CPU|1|0.150|0.159|+18.40|4/9|32.42|-41.9..+39.1|
|one-empty|wall|1|0.154|0.158|+19.77|2/9|30.18|-39.8..+37.1|
|one-active|CPU|2|0.300|0.336|+0.39|4/9|24.24|-37.1..+210.3|
|one-active|wall|2|0.304|0.348|+3.09|4/9|24.86|-27.6..+255.2|
|one-expired|CPU|2|0.183|0.242|+19.55|2/9|17.08|-19.9..+158.5|
|one-expired|wall|2|0.187|0.234|+21.24|2/9|16.63|-13.7..+163.4|
|one-reduced|CPU|1|0.073|0.064|+22.97|4/9|14.04|-43.5..+83.5|
|one-reduced|wall|1|0.076|0.068|+47.09|3/9|19.51|-27.7..+231.8|
|fresh-forty|CPU|40|21.017|10.556|-39.04|9/9|12.52|-57.1..-30.6|
|fresh-forty|wall|40|20.919|10.544|-38.70|9/9|14.76|-56.0..-34.6|
|forty-reverse|CPU|80|33.213|10.670|-65.95|9/9|7.86|-77.4..-53.6|
|forty-reverse|wall|80|33.118|10.830|-65.72|9/9|7.12|-78.4..-54.1|
|forty-cross|CPU|80|29.967|26.660|-8.11|5/9|23.47|-37.5..+11.5|
|forty-cross|wall|80|29.671|27.257|+2.75|4/9|17.77|-37.0..+14.0|
|fresh-thousand|CPU|1000|5071.545|195.739|-96.23|9/9|18.88|-97.4..-91.6|
|fresh-thousand|wall|1000|5139.187|237.083|-94.95|9/9|19.10|-96.7..-92.6|
|thousand-reverse|CPU|2000|15630.862|333.529|-97.64|9/9|33.33|-98.6..-94.9|
|thousand-reverse|wall|2000|15645.620|380.455|-97.31|9/9|35.19|-98.9..-95.8|
|thousand-cross|CPU|2000|17736.293|12332.542|-26.00|8/9|24.22|-62.4..+70.2|
|thousand-cross|wall|2000|17644.558|12355.606|-25.99|8/9|24.05|-61.9..+73.8|

**Decision HOLD:** 1000 fresh 5.07ms→0.196ms, 1000 reverse15.63→0.334ms, robust 9/9. 40 fresh and reverse 9/9 strong. Staggered 1000 improves but noisy. Ordinary expired and reduced control regression signals (absolute ns small, strict gate) rule out exact V1. Preserve evidence; possible V2 isolates broad path from old ordinary route. No numbered patch, no native acceptance.

## Hashes
- `candidate.patch` `50ee654d49acded269da18bd063e7ee026d17c24dd037f31ec909f4f812d0a5f`
- `native-fixture.patch` `14ddc6f0899ffb2e8493e5b000ba00f6634cb054451173462f6558b2db10329e`
- `fixture.rs` `fd8f43e9ded0f8e7d696f83974b5e7a79335232de8f9b9315c63b6ffbce116f5`
- `old_phase.rs` `c12bb1c1f1b1828c872399121ae1e6942a043300c349cc746b33e4ffa57c26f1`
- `new_phase.rs` `159f909abc7ef2e44b07c88087599e84296a2cddf1d2e05353c35b2eb0d4c101`
- `build.sh` `9c561fad9cb5074e2c9b95382c09ea9378c299edd0f17753f529999bbdf38187`
- `fixture-system` `3cbd5dbeb9b50cd2a4423286cc941412d98f04388e722e43dd42af03bdc66e1d`
- `fixture-counting` `a72e5394fbf40762d62b7684ebce547a4eb60051fcdddbaf68da728f03009349`
- `build-system.log` `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`
- `build-counting.log` `abeb92631a2877c8984b23ca56b716272d78c9793ede50d7dd0e89cde643010f`
- `system.log` `3f9db2f925cbe9f6db26fd35a758a3fbdd487b555fb67b29ae1a6043e812deab`
- `counting.log` `053d44b1b21137620977a751f24f6db9570e80ef0a6113d2f8fc974704904884`
