# Research HOLD: TUI draft media URI owner V1

**Decision: HOLD; not accepted, not a numbered architecture patch.** The hosted job completed and exact phase parity passed, but both 2 MiB mismatched-URI controls regressed materially in all nine independent timing triples. Do not use the candidate as a general improvement or run native B merely to count it.

## Scope and source

- TUI base `ce0fb189766649bf7780018b6e11c98e517b1fb9`, clean Cargo.lock SHA256 `09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1`. Candidate V1 SHA256 `b86a34f234fa1e788120025f3e9ce56d5c33f6c0c8d665f590d0173831a1e40d` (10,867 B). Product `packages/cli-rs/crates/tui/src/prompt/attach.rs` ae2fb42b→0d97183c; tests/all/attach.rs 2259dfb2→38cc05a1. No application main, generated API, pin, IPC or Core changes.
- Existing rich-strip preview gate checks current draft and width; on a projection, old code creates a fresh URI owner for every visible item. B keeps the exact positional prior Arc<str> when its bytes equal the current raw URI and otherwise allocates as before; file IDs, filtered order, metadata, geometry, gate and equality remain unchanged. A local multi-file paste accepts at most 32 paths and 20 MiB aggregate (TUI UI prompt_input/attach.rs cb0c96cc), so the ten 2 MiB local **draft** sequence is within its staging limit; this is not a claim that a submitted Core request accepts 20 MiB. The fixture uses generated padded-PNG data URIs and synthetic draft edits, not pixel decode, terminal rendering, real filesystem paste/HTTP, whole TUI or user data.
- A fundamental retained source identity could avoid an exact byte compare on a provably unchanged owner; this candidate does not have such a certificate. Changed same-length late/middle bytes necessarily scan before the old allocation on the mismatch path. The observed adverse controls agree with that extra work. No speculative retune or bypass of failed controls.

## Verified hosted execution

- [GitHub Actions run 53058115352](https://github.com/Qweasd123tg/proteus-modules-dot/actions/runs/53058115352), job 164296195977 success, one-shot branch `ci/tui-ce0f-common-native-a-20270101-v1-3`, immutable commit `37f2c2af5100f75bcf07a3308d8d998bd6e0048c`. Ubuntu 24.04 x86-64; pinned Rust 1.100.1, CPU 0. Artifact 18369290450 (771,724 B, SHA256 `b1cfc8e1f987b08ac2f02b95388f2ee251f1ea721ce6a2f80d0e817ef7e40a16`, expires 2027-01-07). Summary SHA256 `df63bd299bcf9d7524db2d9bb97711f93c999a2bd77494d42c66ece267d35fc4`; all 158 listed report file hashes/sizes independently matched.
- Fresh baseline native A `opencode-tui --test all --no-run --locked` completed 239.023 s; 223 compiler-artifact events, ELF `8df4c0db1d33dd08bf97b7b1862374c6ad6947d8ad9c9b078636630fd0edce24` (234,206,792 B). Native A --list registered 1086 tests; these were **not executed**, and candidate B native integration was not compiled. Native manifest, exact phase extraction and both links passed; this is a source-linked projection phase with common native-A pinned dependencies, not whole-TUI release.
- Same immutable optimized System ELF A/A+B arms, independent fresh process per invocation; separate Counting ELF for memory. Link flags edition 2024, -O, codegen-units=1. System SHA256 `052131f7f335b20ead6be82b9014a9c5ddb09e8992342f5b253285f540987e2e`; Counting `1b111f787ff0a307c2fb15bd014d536ea57b049f5fe5b63fa602aee2da7c611f`. Four case/parity runs, both ELFs exact 26-case step-by-step MediaItem parity incl gate/action/owner and result. All 1642 child receipts independently checked rc=0, no truncation/stderr, exact stdout/stderr byte lengths/SHA; decoded summaries exact. 702 timing, 702 System memory and 234 Counting memory records. All logical identities/control counts/checksums, rotating order, System sample summaries and post-reset Counting monotonic peak/counters rechecked. No excluded records.

## Principal measurements and failure

- Sequential 10×2 MiB draft: 55→10 URI allocation requests, 45 exact owner reuses; URI requested bytes 153,792,430→27,962,260 (125,830,170 avoided). CPU/cycle 27.607→16.034 ms, paired median −41.99%, 9/9 below both A controls. System sampled Pss_Anon increment 51,880→27,320 KiB (−24,560 KiB) and Counting post-reset requested peak increment 53,137,705→27,971,473 B. Requested **retained live** increment unchanged 27,967,003 B: this is a transient copy/allocator churn saving, not a permanent retained URI saving.
- Two width changes on warmed 10×2 MiB draft: 20→0 URI allocation requests, CPU/cycle 18.283→2.253 ms (−87.64%, 9/9 below both). Sampled incremental Pss_Anon 27,320→0 KiB and requested peak 27,967,020→4,540 B; cumulative requested bytes 55,940,492→15,532. End retained live stays equal; sampled Pss_Anon retained delta −16→0 KiB reflects allocator pages, not a retained-owner finding.
- Repeated duplicate sequence 10×2 MiB: 10→1 URI allocation requests, CPU 6.116→3.907 ms/cycle (−36.38%, 9/9), sampled Pss_Anon increment 5,464→2,732 KiB. Width/rename/successful reuse are strong phase effects, not full app acceleration.
- **Late-changing same-length 2 MiB**: CPU 308.233→399.447 µs/cycle, paired +29.92%, A/A noise 2.5%, 9/9 B slower than both A; wall +29.91%. **Middle-changing + width 2 MiB**: 275.653→323.359 µs/cycle, paired +17.34%, noise 1.3%, 9/9 slower; wall +17.34%. Both retain identical two URI allocations (5,592,452 URI bytes), identical Counting peak increment 2,797,126 B and sampled Pss_Anon increment 2,732 KiB. No compensating memory win. These are legal receiver-compatibility synthetic edits, not measured frequency of a stock paste replacement. Small/empty/typing/disabled/cold cases show no material broad adverse result; small late/remove-first controls are roughly +1%. Strict changed-path gate nevertheless fails, with consistent order-independent direction.

## All timing controls

Units µs per complete fixture cycle (not per image). A = median of the mean of two same-case baseline runs in each triple; B = median candidate. Δ = median paired (B−A)/A; AA = median absolute A0−A1 relative to their mean. +/− = number B strictly above/below both A runs across nine triples (ties neither). CPU is thread CPU; wall is in-fixture elapsed. Repetitions and input cardinality are in plan.json.

| Case | CPU A→B | CPU Δ / AA / +,− | Wall A→B | Wall Δ / AA / +,− |
|---|---:|---:|---:|---:|
| empty_cold | 0.121→0.123 | +0.05% / 2.1% / 3/1 | 0.121→0.124 | +0.03% / 2.2% / 3/1 |
| single_cold_1k | 0.729→0.724 | -0.60% / 1.2% / 2/4 | 0.732→0.724 | -0.59% / 1.1% / 2/4 |
| single_cold_2m | 122.102→121.487 | +0.19% / 3.9% / 2/3 | 122.230→121.606 | +0.12% / 3.7% / 2/3 |
| append_2_1k | 2.757→2.730 | -1.01% / 1.4% / 0/6 | 2.757→2.739 | -1.09% / 1.6% / 0/5 |
| append_10_4k | 58.993→56.936 | -3.66% / 0.9% / 0/7 | 59.002→56.946 | -3.66% / 0.9% / 0/7 |
| append_10_2m | 27607.406→16033.762 | -41.99% / 1.2% / 0/9 | 27612.357→16035.125 | -41.98% / 1.2% / 0/9 |
| append_32_64k | 3455.653→2500.607 | -27.46% / 0.7% / 0/9 | 3467.145→2500.938 | -27.70% / 0.8% / 0/9 |
| typing_1_1k | 0.325→0.330 | -0.69% / 1.1% / 3/3 | 0.325→0.331 | -0.50% / 1.1% / 3/3 |
| typing_10_2m | 2.789→2.819 | +0.65% / 0.8% / 4/2 | 2.792→2.826 | +0.65% / 0.8% / 4/2 |
| width_1_1k | 1.337→1.271 | -3.99% / 1.6% / 0/9 | 1.339→1.271 | -3.85% / 1.6% / 0/9 |
| width_10_2m | 18283.461→2253.251 | -87.64% / 1.5% / 0/9 | 18285.711→2254.334 | -87.64% / 1.5% / 0/9 |
| disabled_cold_10_2m | 0.610→0.606 | -0.60% / 0.7% / 3/5 | 0.611→0.607 | -0.60% / 0.7% / 3/5 |
| toggle_1_1k | 0.721→0.723 | -0.26% / 1.2% / 2/3 | 0.723→0.723 | -0.37% / 1.6% / 2/3 |
| toggle_10_2m | 11225.552→11258.067 | -0.26% / 0.7% / 2/5 | 11228.941→11261.978 | -0.26% / 0.7% / 2/5 |
| rename_1_1k | 1.926→1.908 | -0.92% / 0.9% / 3/6 | 1.930→1.908 | -1.11% / 1.1% / 3/6 |
| rename_1_2m | 217.538→94.166 | -56.71% / 2.5% / 0/9 | 217.682→94.302 | -56.68% / 2.7% / 0/9 |
| late_changed_1_1k | 1.978→2.000 | +0.91% / 0.8% / 6/1 | 1.981→2.001 | +1.00% / 0.7% / 6/1 |
| late_changed_1_2m | 308.233→399.447 | +29.92% / 2.5% / 9/0 | 308.367→399.572 | +29.91% / 2.5% / 9/0 |
| middle_changed_width_1_2m | 275.653→323.359 | +17.34% / 1.3% / 9/0 | 275.795→323.492 | +17.34% / 1.3% / 9/0 |
| remove_first_10_4k | 15.936→16.021 | +0.98% / 0.9% / 6/0 | 15.981→16.058 | +0.83% / 0.8% / 6/0 |
| remove_last_10_4k | 20.726→19.727 | -4.38% / 1.0% / 0/9 | 20.741→19.734 | -4.46% / 0.9% / 0/9 |
| reorder_10_4k | 17.524→17.069 | -1.30% / 1.7% / 0/8 | 17.530→17.076 | -1.42% / 1.9% / 0/8 |
| duplicate_2_1k | 2.543→2.455 | -3.19% / 0.7% / 0/9 | 2.547→2.456 | -3.30% / 0.7% / 0/9 |
| duplicate_10_2m | 6116.253→3906.537 | -36.38% / 3.0% / 0/9 | 6120.630→3907.594 | -36.37% / 3.0% / 0/9 |
| mixed_remote | 11.583→11.428 | -1.27% / 0.4% / 0/9 | 11.619→11.460 | -1.04% / 0.4% / 0/9 |
| mixed_local | 12.548→12.271 | -1.69% / 0.3% / 0/8 | 12.564→12.306 | -1.77% / 0.3% / 0/8 |

## All memory and allocation controls

System columns are sampled anonymous PSS KiB above each fresh process baseline, not exact peaks: maximum across baseline/during/after/retained/release; retained is after final action minus baseline. Counting columns are requested bytes, distinct from PSS, excluding **pre-reset historical peak**: peak = maximum post-reset observed requested live peak minus baseline live, cumulative = retained cumulative requested allocation/reallocation bytes. Median matched A/B as above, System nine triples and Counting three. Requested retained live increment equal across all 78 Counting triples. URI requests/reuses are logical owner-allocation counts per cycle, not network requests. Raw chronological VmHWM is approximate RSS: 424 downward transitions in 267/702 System memory invocations, largest decrease 240 KiB. All retained, reported original raw samples and observed maxima, never clamped.

| Case | Pss max Δ KiB A→B | Pss retained Δ KiB A→B | Requested peak Δ B A→B | Cumulative requested B A→B | URI requests A→B | B reuses |
|---|---:|---:|---:|---:|---:|---:|
| empty_cold | 4→4 | 4→4 | 40→40 | 45→45 | 0→0 | 0 |
| single_cold_1k | 8→8 | 4→4 | 2,529→2,529 | 2,564→2,564 | 1→1 | 0 |
| single_cold_2m | 2,740→2,740 | 2,740→2,740 | 2,797,369→2,797,369 | 2,797,404→2,797,404 | 1→1 | 0 |
| append_2_1k | 12→8 | 12→8 | 6,424→5,016 | 6,847→5,439 | 3→2 | 1 |
| append_10_4k | 148→88 | 148→88 | 113,569→64,033 | 341,741→94,061 | 55→10 | 45 |
| append_10_2m | 51,880→27,320 | 51,880→27,320 | 53,137,705→27,971,473 | 153,832,661→28,001,501 | 55→10 | 45 |
| append_32_64k | 5,636→2,780 | 5,636→2,780 | 5,528,477→2,818,333 | 46,554,687→3,192,383 | 528→32 | 496 |
| typing_1_1k | 4→4 | 4→4 | 5→5 | 5→5 | 0→0 | 0 |
| typing_10_2m | 0→0 | 0→0 | 5→5 | 5→5 | 0→0 | 0 |
| width_1_1k | 12→8 | 12→8 | 2,286→878 | 4,642→1,826 | 2→0 | 2 |
| width_10_2m | 27,320→0 | -16→0 | 27,967,020→4,540 | 55,940,492→15,532 | 20→0 | 20 |
| disabled_cold_10_2m | 0→0 | 0→0 | 40→40 | 90→90 | 0→0 | 0 |
| toggle_1_1k | 8→8 | 8→8 | 40→40 | 2,609→2,609 | 1→1 | 0 |
| toggle_10_2m | 0→0 | -16→-16 | 768→768 | 27,971,042→27,971,042 | 10→10 | 0 |
| rename_1_1k | 12→8 | 12→8 | 2,297→889 | 5,141→2,325 | 2→0 | 2 |
| rename_1_2m | 2,732→0 | 0→0 | 2,797,137→889 | 5,594,821→2,325 | 2→0 | 2 |
| late_changed_1_1k | 12→12 | 12→12 | 2,286→2,286 | 5,128→5,128 | 2→2 | 0 |
| late_changed_1_2m | 2,732→2,732 | 0→0 | 2,797,126→2,797,126 | 5,594,808→5,594,808 | 2→2 | 0 |
| middle_changed_width_1_2m | 2,732→2,732 | 0→0 | 2,797,126→2,797,126 | 5,594,322→5,594,322 | 2→2 | 0 |
| remove_first_10_4k | 64→64 | 64→64 | 54,006→54,006 | 121,435→121,435 | 19→19 | 0 |
| remove_last_10_4k | 64→16 | 64→16 | 54,006→4,470 | 121,433→22,361 | 19→1 | 18 |
| reorder_10_4k | 72→28 | 72→28 | 59,580→15,548 | 127,114→39,050 | 20→4 | 16 |
| duplicate_2_1k | 8→8 | 8→8 | 4,946→3,538 | 5,299→3,891 | 2→1 | 1 |
| duplicate_10_2m | 5,464→2,732 | 5,460→2,732 | 5,595,114→2,798,866 | 27,977,439→2,811,207 | 10→1 | 9 |
| mixed_remote | 20→16 | 20→16 | 6,747→5,299 | 16,419→10,707 | 9→3 | 6 |
| mixed_local | 20→16 | 20→16 | 6,913→5,425 | 16,839→11,007 | 13→4 | 9 |

## Evidence and limitations

- Exact source/plan/complete and compact decoded per-record rows are preserved beside this report. Full raw hosted stdout/stderr receipts SHA256 `aedfa128633b47e7b2d1e0f433672f236894e9c4c8b1462bafb27ed8496692e8` (2,419,663 B); original timing summary `84d22ef4146641f2b9722927afcbbf5e569ebf19c92b07c421ee84cff38f2b5a`; memory summary `d5e6ba487d956ca1607ba4277aadd0c6148f555b27a8dd0626b670d0e94ba861`; completion receipt `1dda1f6dafaed6450b6b4ec26e01e677c1ff843577bcc8446951ac04a4e2cc2f`. Raw artifact is authenticated by GitHub digest; compact JSONL derivatives retain every decoded summary row, in original relative order, without publishing duplicate base64 receipts or runner paths. No rows filtered.
- This is one public runner and a projection phase using realistic legal draft sizes but synthetic data/edit sequences. No native candidate B tests, whole-app PSS/RSS, real graphical frame timing, output image/pixel comparison or user-session frequency claim. Preserve negative result; no patch count.
