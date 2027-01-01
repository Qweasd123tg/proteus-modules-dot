# Android: skip the already-proved footerless suffix in the TPS badge (V1)

**Status: isolated target GO; product priority HOLD. Not accepted or numbered.** This is a safe-Rust local visual lookup experiment, not a whole-app performance result.

## Source and scope

Android base `5abc0eed3b85dd504965d51273768bc313cac695`.

| Source | Original blob | Candidate blob |
|---|---|---|
| `gpui-lab/src/session.rs` | `f04e1e02582351b551e5a4f0bdd92e9d07b8a328` | `5224f84606af93207a322e3811781e2d5301d907` |
| `gpui-lab/src/ui/widgets.rs` | `5af18fc1b08c51d8fc9768ee5ceca087cff899b8` | `ac71aa6a268f1e82a3567e750defc061032d4e72` |

Candidate 9,556 B, SHA-256 `04da98f401479628c3392e4136e5ababd2eb911569c04993b38266d683ec1741`, verified strict forward/reverse application to exact fetched sources. Candidate artifact: `android-badge-turn-prefix-v1-5abc-source/candidate.patch`.

The old visual badge reads the cached latest turn and, on selected-model historical fallback, scans the entire reversed raw row deque to skip that same footer. The candidate yields the same latest reference and scans only the older prefix. The maintained last-turn index already proves the newer suffix contains no footer. No new persistent index, allocation, history truncation, model-selection semantics, or other state/behavior changes.

The client can retain 4,100 rows in a legitimate manual reading sequence (40 earlier 100-row pages and 100 live rows); a footer at index 3 would leave 4,096 footerless rows. Manual paging is not subject to the background prefetch cap. Model picker/deferred selection does not discard reading history; old live TPS may not match the selected route. **Actual Desktop-produced visual row multiplicity and frequency are unproven:** some records can be compressed into spans. A sample with 4,096 raw tool records is not necessarily a 4,096-display-row case.

## Isolated result

Rust 1.100.1, optimized std-only fixture with exact old/new iterator and unchanged `speed_sample`, projected Row containing only its TurnInfo field (not native Message stride). 27 exact owner/pointer parity cases, including empty/invalid markers, newest unmeasured, ambiguous versus qualified route, live/latest/older matching and wrapped deque. 729 timed records (486 A, 243 B; nine balanced A/A/B triples per case). All roster identities, owner/checksum, child process CPU clock, output protocol and cleanup verified. CPU is true child CPU time divided by iterations, wall is fixture timing divided by iterations. Paired change is median of B relative to the mean of the two A samples in each triple; individual arm medians can differ from paired percentages.

| Target | CPU per call A → B | Paired CPU | Paired wall |
|---|---:|---:|---:|
| Older, 100-row suffix | 124.87 → 62.95 ns | −50.91% | −51.30% |
| Absent, 100-row suffix | 127.63 → 62.08 ns | −52.25% | −52.61% |
| Older, 4,096 suffix | 3.643 µs → 82.43 ns | −97.76% | −98.10% |
| Older, 4,096 wrapped | 3.385 µs → 75.67 ns | −97.84% | −98.11% |
| Absent, 4,096 suffix | 3.515 µs → 67.29 ns | −98.05% | −98.25% |
| Sparse older prefix, 4,096 suffix | 7.090 → 4.383 µs | −38.26% | −38.40% |
| Older, 8,192 suffix | 6.965 µs → 81.90 ns | −98.89% | −99.02% |

All nine B samples beat both paired A samples for each target. But the absolute saving in the 4,096 older case is only **3.56 µs per projected lookup**. Even at a hypothetical 60 genuine badge renders per second in that exact state, it saves about **0.214 ms CPU per second (0.0214% of one core)**. No observed rate of 60 or sustained occurrence of this state is claimed.

| Ordinary/early control | CPU per call A → B | Paired CPU |
|---|---:|---:|
| Latest, 2 rows | 59.88 → 54.16 ns | −19.43% |
| Latest, 10 rows | 54.22 → 48.84 ns | −9.45% |
| Older, 10 rows | 70.55 → 67.83 ns | −8.84% |
| Valid live, 10 rows | 43.78 → 44.46 ns | +3.55% |
| Missing selected option | 10.99 → 13.00 ns | +2.97% |
| Latest, 4,096 suffix | 53.25 → 54.19 ns | +4.10% |
| Live, 4,096 suffix | 45.93 → 46.17 ns | −3.84% |
| Missing selected, 4,096 suffix | 11.51 → 11.09 ns | −3.44% |
| Empty, synthetic | 33.55 → 36.00 ns | +7.30% |

Empty is adverse (+7.59% paired wall, 5/9 B slower than both A, A/A median spread 3.74%, paired range −32.30% to +92.13%); not a clean ordinary-pass assertion. Valid-live ordinary A/A spread 11.29%; missing-option 19.91%; wide latest had one retained outlier, 498 ns versus paired 55/65 ns, and +4.10% median with A/A 8.78% spread. No majority of controls is removed or retuned.

All 1,458 checkpoint PSS observations present. Every one of the 729 within-child timed-minus-before PssAnon deltas was **0 B**; there is no demonstrated memory saving. Barrier samples are neither transient peak nor after-retirement evidence.

## Evidence and decision

Fixture 12,511 B, SHA-256 `5218638763ca4a459292a5008fb51e042051f83cc9be8bc9e1428d6d9286fd7e`.
Actual ELF 4,555,856 B, SHA-256 `7699d1cff4e5f8367aa718781e90c3c0e01aeaf62009084c2f7081853edd6f71`.
Actual list SHA `053d008552cc65a63101f967f08f9a832751dfc2f2b3c557cc3db565a832769b`; parity SHA `c1ee82626a4db921a4fb664fe0eec9941c4ab15a097ef21013bed1cc69c18dac`.
Raw 617,209 B SHA `6b664a27e62da163f79025f87373d396a54c156c636efc5063dab06682d2eec7`; COMPLETE SHA `ef3c4717314bebcb3f14834af41f64efbc5aa7b5db488f34d792a36dfaa73363`; plan SHA `875b5c71c24896c6a76d71c1b55424a02224aa10a395cdd808085a6fbab69b5d`; timing runner SHA `8c19e56383a5ba93a688b7f02b53b8a3b91fa86cdf05940fbda8a5c3e5dc254e`.

Source marker lifecycle tests added (manual page/slide/rewind/release/invalid marker) have not run against actual Thread. Native Android UI/GPUI and real producer workload have not been validated. The projected algorithm clearly removes repeated work, but absolute benefit is too small and workload too uncertain to rank as a major campaign win. Preserve the candidate as research; no product acceptance or count. A future decision requires exact actual Thread lifecycle tests, native badge/render equivalence and a real producer trace with meaningful fallback frequency. Do not infer full-app CPU, latency, memory or FPS from this phase.
