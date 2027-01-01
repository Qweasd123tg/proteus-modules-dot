# TUI Markdown export projection V1: measured HOLD

**Status:** negative result, no numbered patch and no native B integration build. The hosted common native-A build and both isolated release links succeeded, and the entire measurement suite completed. Semantic fixture parity passed. The substantial target reduction does not clear the ordinary and compatibility cost gate.

- Base: `Proteus-harness/Proteus-tui@ce0fb189766649bf7780018b6e11c98e517b1fb9`; exact lock SHA-256 `09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1`.
- Product candidate SHA-256 `04ef4ae37e3a4ee729c2db6795b84f59ed4650eb3d3e128d11955d632cecdad1`. Changes concern `packages/cli-rs/crates/api/src/client.rs`, `crates/api/tests/all/api.rs`, `crates/tui/src/routes/session/actions.rs` and `crates/tui/src/routes/session/actions/markdown_export.rs` (paths after `packages/cli-rs/` abbreviated). No dependency pin, Core or protocol changes.
- [Hosted V1.3 run 53058115352](https://github.com/Qweasd123tg/proteus-modules-dot/actions/runs/53058115352). Fresh baseline native all-test executable SHA `8df4c0db1d33dd08bf97b7b1862374c6ad6947d8ad9c9b078636630fd0edce24` (234,206,792 bytes, debug test profile). That is baseline link and test registry evidence, not candidate native B execution.
- Hypothesis: for Markdown export hiding reasoning or tools, release each fully decoded assistant row's omitted content during JSON reading instead of retaining every decoded tool/think payload until export. Preserve the ordinary generic Value decode, surrogate repair, duplicate/first-key semantics and original errors through compatibility fallback. This is early ownership retirement, not avoiding all payload decoding or reducing wire size.

## Measurement and parity

The actual old/new source-extracted local decode and optional Markdown clipboard writer use one pre-existing synthetic JSON response body, on one CPU. The fixture models the archive producer's single tool item per assistant row with a printable 199,968-byte capped tool result; the separate wide-one-row shape is external-compatible stress only. Fixture preparation and semantic identity check are outside timing. All output comparisons, 112 product cases, 12 boundary checks and 60 registered cases pass on each System and Counting fixture ELF. Independently reconstructed all 2,452 exact raw records: 1,620 System timing (60 cases × nine A0/A1/B triples), 648 System memory, 180 Counting memory, four case/parity commands. Every exit is zero, stderr empty, raw SHA and full reconstructed summaries match. All measurements, including unfavorable cases, remain in the hosted evidence.

Timing numbers below are medians of per-call CPU observations and median of paired B / mean(A0,A1). Wall agrees at stated precision. AA is median within-triple old CPU max/min spread; wins count B below paired A mean.

| Case | Old → new CPU | Paired CPU | Wins | AA |
|---|---:|---:|---:|---:|
| 500 separate hidden 199,968-B tool outputs, 100,192,563-B JSON | 52.763 → 13.215 ms | −74.7% | 9/9 | 1.8% |
| Same, decode + clipboard writer | 52.762 → 12.962 ms | −75.8% | 9/9 | 1.6% |
| 100 hidden 199,968-B tool outputs | 6.849 → 2.785 ms | −59.5% | 9/9 | 1.3% |
| Ten hidden 1-KiB tool outputs | 40.519 → 37.295 µs | −8.4% | 9/9 | 1.1% |
| Empty ordinary, both visible | 2.345 → 2.349 µs | −0.3% | 6/9 | 1.8% |
| One ordinary visible 1-KiB tool, hide reasoning | 8.941 → 9.177 µs | +2.3% | 0/9 | 0.6% |
| Ten ordinary visible 1-KiB tools, hide reasoning | 40.517 → 41.466 µs | +2.3% | 0/9 | 0.7% |
| 1,000 ordinary plain rows | 1.349 → 1.386 ms | +2.7% | 0/9 | 0.7% |
| 100 mixed rows, tools visible / hide reasoning | 260.311 → 269.978 µs | +4.0% | 0/9 | 1.3% |
| Valid last duplicate after wrong-shape middle duplicate, 1 KiB | 8.624 → 16.861 µs | +95.3% | 0/9 | 0.9% |
| Same compatibility shape, 6,595,820-B JSON | 1.496 → 2.657 ms | +77.9% | 0/9 | 1.6% |
| Repaired lone surrogate, 50 × 4 KiB | 725.611 → 912.151 µs | +25.4% | 0/9 | 0.6% |
| Invalid number, 50 × 4 KiB | 492.030 → 676.246 µs | +36.6% | 0/9 | 1.2% |
| Invalid string, 50 × 4 KiB | 542.605 → 727.048 µs | +33.7% | 0/9 | 1.7% |

The 500-output target samples have >=20 ms CPU for all 27 observations; 100-output, 100-mixed and some other short cases include <20 ms samples, disclosed rather than discarded. Additional legal compatibility controls include surrogate-visible and surrogate-earlier-duplicate (+25.4%, +25.0%, both 0/9) and special first raw-value keys (+29.6% raw, +36.8% escaped), plus first special number root (+72.5%). Large invalid earlier duplicate (+11.0%, 0/9) also fails. All nine B samples in ordinary one- and ten-visible-tool cases, mixed-visible case and listed surrogate fallback cases exceed both same-triple A observations. Plain 1,000 exceeds both in 8/9. These are consistent directional ordinary/fallback losses, not one noisy outlier.

## Ownership measurements

Requested allocator counters are not RSS and the sampled PssAnon values are deltas relative to each process's already-resident raw-body baseline, not whole-process or whole-app memory.

- 500 hidden tools: requested live-byte high water **102,329,755 → 1,206,089 B**, retained result bytes **102,329,387 → 1,006,995 B**; after dropping result both return to baseline. Requested allocation events **30,622 → 30,622**, total requested bytes **102,732,967 → 102,732,967**. Thus the gain is early release rather than less allocation traffic. Separate System cases (18 A/9 B) retained PssAnon delta median **100,884 → 1,592 KiB**, after result drop **2,888 → 1,592 KiB**.
- 500 hidden tools + clipboard: same requested high-water reduction, but retained text **280 → 280 B**. Separate System PssAnon retained delta **2,888 → 1,592 KiB** because intermediate decoded trees have already been dropped. Do not mislabel this as a sampled 100 MB clipboard RSS peak.
- 100 hidden tools: requested high water **20,475,307 → 409,641 B**, requested retained **20,474,939 → 210,547 B**, sampled System retained PssAnon delta **20,192 → 608 KiB**. Wide-one-row stress retains less after the projection but reaches almost the same requested high water (10,148,325 → 10,144,407 B), matching its one-row lifetime.
- Large accepted last-duplicate fallback increases requested allocation events **6,229 → 12,454**, requested bytes **7,117,155 → 14,233,523**, nearly a second full parse. Surrogate repair likewise repeats a portion of work.
- Linux VmHWM is approximate: 137 of 648 System memory observations have a downward step (largest −224 KiB). All source samples are preserved; no exact monotone RSS-peak claim.

## Evidence identities (SHA-256)

| File | SHA-256 |
|---|---|
| Plan | `af209b790362b9d2c7cfeeb95f6c845a6def3fdbf244aeea758cfc0ac1e0c19a` |
| Fixture source | `5e5864bf4af51e5b77d0dd355962dc6a849e2fc3809e90c7459982b5ad795df8` |
| Guard | `8bdc08c974ef5aab340d6f9ca045b346bba4e8ad06f84a75cb5945ac9e5029a0` |
| Fresh System ELF | `59d9cfaaf537937210c8641488ead88964de6ac3b1928779ddcef6525527d6b2` |
| Fresh Counting ELF | `a017ce2d8aa7fb3c8dc47c2789f88c0e97d7ff73235cccf8c5fdd51992713b92` |
| Native-A dependency manifest | `abbc74325cba61f6f695fbc4eea33ba0225357ca58d7d72499d8da9232f28a4b` |
| Complete receipt, 1,408 B | `c86a21d08b59886ec0d2fb8b72192827afed95fa60cb87feca61df579a1154b4` |
| Raw JSONL, 3,131,504 B | `ab207a815d230bae682b74b8a9b0adb9b406c8cf2fd6640f103f8da5e1476d76` |
| Timing JSON, 864,318 B | `f19f1ea5bbffece245f1b7b6e7e0e01469680b15de13a886b309a726182a4e34` |
| Memory JSON, 719,037 B | `d6eca34364c5d7ff37e80894c875b2678b83767ba8275b6d12929ebabaa3c60f` |

**Decision:** HOLD. Preserve the promising lifetime observation, but do not publish the product patch as accepted or link native B for this version. The severe compatibility cost is a structural duplicate-parse issue and ordinary visible/unchanged content also exhibits adverse directional costs. A future candidate would need a single-pass exact compatibility path or materially stronger proof without changing authority or wire semantics, then fresh ordinary/error controls and native tests. No HTTP/export I/O, full TUI performance, gesture/device, RSS peak, or prevalence claim.
