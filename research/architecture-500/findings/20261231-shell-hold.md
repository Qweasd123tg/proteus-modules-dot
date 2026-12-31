# TUI stable Shell projection — HOLD, no acceptance number

**Status:** source peer GO and both isolated linked parity runs pass. HOLD under substantial-perf gate: meaningful allocation-count reduction but small byte volume and no stable heavy CPU benefit. No app apply, pin/branch/ABI change, or full native UI/Store transport/whole-app/FPS claim.

## Provenance and operation

- TUI `proteus` base `ce0fb189766649bf7780018b6e11c98e517b1fb9`; cumulative current source. `packages/cli-rs/crates/tui/src/routes/session/tools/shell.rs`, preblob `3a2ddde7c481b6577ad555de5812b884b0351325`, postblob `768f0283430c3f582d4c1123f8b03e465a23c33f`; patch-id `16dab003a17c10be730a7332f3b0d5a195f3e563`. One product file, no app apply; exact forward/reverse apply-check passed in current/before/after trees. AGENTS.md read.
- `CallInput` borrows current ID, shell, command/error, directory; in-place Call retains every equal field, skipping empty path formatter/environment lookup and redundant disclosure-key formatting; named lookup once. First/id change rekeys, exact printed comparison/materialization, stopped, status, permission, width, named listing, watch/load/paint decisions unchanged. Nonempty formatter unchanged. No new persistent cache, raw content comparison retained; not #1122 command/error-only reuse or raw paged shell drain.
- Existing real diagnostic [published TUI diagnostic](../profiles/tui-native-diagnostic-20261231/REPORT.md), `perf::tool_stream`: 200 actual host updates, synthetic 42 completed tools, a 2,097,120 B shell result (not live Core/tool runtime), 61,895 UI-thread allocation calls/17,461,090 B churn, 2,004.577 ms normal unoptimized diagnostic CPU. Separate N128 sampling Shell.update 12.8+5.3% alloc-frequency, not CPU/bytes.
- Fixture `linked.rs` source-extracts entire actual old/new Shell::update and Call/stopped/Props output/status/error/metadata/content and ResultText, exact pinned text/path formatter, real Store Memory shell state + typed ToolInput. Switch/watch/load/paint are equivalent decision probes, not real timer, widget, native IO or render. Uses existing optimized Store rlib (same actual Store tree except unrelated additive waiting helper) and API pinned artifacts. Separate System / Counting global allocators, Rust1.100.1 -O codegen-units=1, taskset CPU5, sequential runs. System no counting allocator; Counting no timing. Both return **8002 exact** projected call/output/disclosure/listed/watch/load/paint cases including state deletion, streaming/error/stopped/unknown, aliases, paths, permission, multipart/tool file content. Product unit tests not built/run as part of this source-linked fixture.

## Allocation counts and bytes (200 iterations; separate Counting image)

|Case|Rows|Changing|Old calls|New calls|Old B|New B|
|---|---:|---|---:|---:|---:|---:|
|tiny-stable|1|false|800|0|7400|0|
|tiny-changing|1|true|1300|600|8800|2500|
|named-listed|1|false|1800|600|15000|4400|
|named-unlisted|1|false|1400|200|13400|2000|
|mid-stable|1|false|800|0|7400|0|
|heavy-eleven|11|false|9000|0|86400|0|

Heavy source phase 9000 calls → 0, 86,400 B → 0. Relative to different whole host baseline totals this is numerically 14.54% of calls and 0.495% of allocation bytes; no inferred whole-app saving. Synthesized heavy phase 11 anonymous siblings (10×24KB + one 2.097MB), 200 loops, not every UI component or exact integrated output shape. Raw large output scan unchanged.

## System allocator timings, 9 alternating A/B/A and B/A/A brackets

`old=(A1+A2)/2` per trial. ms columns separately medians; paired percent = median(B/old−1), wins = B<old, A/A = median(abs(A2−A1)/old). Thus paired percent can disagree with ratio of medians. CPU = /proc/thread-self/schedstat; wall = Instant. Shared host substantial variance; no stable result for heavy.

|Case|Metric|Iters|Old median ms|New median ms|Paired Δ%|Wins/9|A/A abs median %|Pair range %|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|tiny-stable|CPU|20000|15.999|12.001|-39.83|7/9|39.61|-60.0..+26.4|
|tiny-stable|wall|20000|17.143|10.399|-34.05|8/9|18.68|-62.7..+19.4|
|tiny-changing|CPU|20000|28.022|22.337|-16.75|8/9|15.38|-47.5..+12.4|
|tiny-changing|wall|20000|27.556|22.842|-15.08|7/9|12.13|-41.9..+43.0|
|named-listed|CPU|20000|48.070|40.126|-16.64|8/9|8.11|-32.9..+15.0|
|named-listed|wall|20000|48.964|41.613|-16.72|8/9|10.26|-24.8..+7.3|
|named-unlisted|CPU|20000|10.000|7.783|-42.98|9/9|41.18|-66.7..-0.3|
|named-unlisted|wall|20000|10.608|5.831|-45.85|9/9|8.56|-60.4..-34.7|
|mid-stable|CPU|5000|4.005|4.002|+0.16|3/9|20.42|-55.9..+52.7|
|mid-stable|wall|5000|5.525|3.377|-23.47|7/9|12.13|-58.1..+19.1|
|heavy-eleven|CPU|200|34.025|40.005|-6.05|5/9|35.09|-39.2..+76.3|
|heavy-eleven|wall|200|35.103|36.348|-8.73|5/9|28.09|-32.4..+78.0|

Named unlisted wall robust -45.85%, 9/9, A/A8.56%; ordinary changing and listed generally improve, no stable ordinary regression identified. Heavy CPU -6.05% paired 5/9 amidst A/A35.09%, separate medians34.025→40.005ms; wall -8.73% paired 5/9 A/A28.09%. Retaining this exact result rather than retuning. No PSS/retained memory claim.

## Hash manifest

- `candidate.patch`: `1b9e97744036eee9b240ab0e2d787c7f00af30279e91dfb866223e0c284da8da`
- `linked.rs`: `b4d4ee8bf8d5584f9101839654a5bc06749a371a0fdd046a46f529463447f8cc`
- `build-linked.py`: `107af2884ae4a19470c13190f2593d35f3fd73941fd6aa1afb3811b670b8f621`
- `linked-system`: `4ec6d410d606d1d10ef8d68190157b448a944777b52602a806eb77117a51e58e`
- `linked-counting`: `fc338cd48d650212b43feb7cccf4bf284fa0412f0fe280cb729faabe18d6201d`
- `build-system.log`: `fcf6087397a1854989f5724c5642454d025da8377e654fbb52bf522038903dc6`
- `build-counting.log`: `65f82b19ae8bf038cbbd5e4ee3e2c31e4e965f59ee5a383035e82989ae482be5`
- `libopencode_store.rlib`: `47cecbfeea9bc2efcd575c9d7b50b8f11db36215ab6d782f5ba6895583df501a`
- `system.log`: `3885ae21f57432d10c5210aad8fb7723b603217b251cd06662df566f8deb0652`
- `counting.log`: `21751e4b132e4319bbb49f58e54b4f26574822674744f56ca0864e56c697762e`
