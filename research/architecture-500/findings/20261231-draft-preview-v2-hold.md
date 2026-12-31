# Decoded draft-preview reuse V2: HOLD

Actual latest Desktop 032b25c6a1210e45c83b0fa44da62b2840ca273e; local composed 640c101dd84a7333fa5d7c69e92f236d7501d243. Only src/ui/chat/attachments.rs staged in isolated directory; no shared edits, Cargo/native/real GPU tests, or publication.

Candidate preserves independent Arc<Vec<u8>> original per occurrence, wire/messaging admission/order and unique IDs and completion cells. Exact same name+length+bytes selects a weak predecessor cell only; after original bounded loader admission, reuse only live successful immutable raster. Failed/pending/removed/out-of-order predecessors retain baseline independent decode. V1 raw-owner sharing superseded due queued-worker cancellation widening; V2 removes raw alias and adds native source test of enqueued A worker canceled while B lives. Native test uncompiled.

## Identity
- candidate.patch: fd7cf7521bceef73a075301bdece3270d8a3a453a1b5e0062081218bb814b254
- candidate-clean.patch: f857bc7aa70ffdf5321f880db1bd7a2ea6d89c37e2aab985baff19e8cd6bb3fa
- fixture.rs: 83ac13a2a20b5cd293565447808edd8dc2d7c4295734ed40dce6d428772f7d15
- build.sh: 27a52a28552b016bc19eba03a25056821f278a942d7bebca00cf45a8569da495
- fixture-system: d3fee1f115044ccebd3b23cd3967f688a6dc20cb90dc76e6c7a1ceb353e0e47d
- fixture-counting: db0548228cbc304d13eab1dac65e7bc30c187e0cf519099cc15367fbc474d944
- system-parity.log: eb07da9ca0864bac5697d427c8a5ec4303da4b7885bafa6a3b80a6758c583bec
- counting-parity.log: eb07da9ca0864bac5697d427c8a5ec4303da4b7885bafa6a3b80a6758c583bec
- system.csv: 95172de1ce0a64a04b9d777a8d5de903cd200434e34791822ece488b687b5d5c
- counting.csv: df875b5c38f722cb319541b1e130d406c04cbef5b8996ab65bd2a3b7eefeeb55

- Patch-id f8ac21632115b961099b294ef985ce4bf81b7dfb; cumulative 4c41a788fbd43df678d18dcee021d9d9362f1157 → bc049690efaa07e7bfc1c4c2bee62ed455e6bc74; clean 75b9a5fa14a6fe883dd2237a984964f87c0ef854 → 850637e36b12ff5ef30dd9ef28c3cd620021140f. Both apply/reverse checks PASS.
- Decoder source actual exact blob eb710154ff26d2d8155e5408be1bf5e2e032580d plus row c275d1fd61d7ecad56ac37ba978817d4c7984bb9. Product add_prepared/remove/budget, contract checks, aspect prep and predecessor extracted exactly. Source-linked pinned full decoder and exact immutable SmallVec frame owner; serial loader-body wrapper; no native GPUI scheduling/atlas simulation.

## Exact parity and memory

Identical System/Counting parity bytes, all 10 legal cases plus order/pending/failed/removed source/completed and exact budget/errors. Input generated outside timed phases, Prepared produced before baseline. 4 repeated actual GIFs each 32,916 compressed B, 131,664 encoded B total unchanged; 128×180² frames each, 4,147,200 pixels below 4Mi-pixel cap, 4 decoder attempts→1 after FIFO admission. Unique raster 66,355,200→16,588,800 B (−49,766,400 B / 47.4609 MiB). 2 duplicates 33,177,600→16,588,800 B. 4 static PNGs 1,179,648→294,912 B. Distinct names and legal 4×903,635B late mismatches unchanged exact pixels/delays/owners/attempts.

Counting GIF4 admission+preview: allocation calls 1106→284, requested allocated 67,214,968→16,804,198 B, freed while state live 830,168→207,710 B; live allocation delta in measured interval 66,384,800→16,596,488 B. Baseline Prepared/source input allocated outside interval; eventual free includes it; exact raw encoded owner bytes retained independently. Neither Pss_Anon nor VmHWM are attributable to candidate alone in this one-process paired fixture; no RSS/whole-program/GPU claim. Ordinary allocation counters exactly unchanged.

## System paired timing (exclusive CPU5, 9 A/B/A or B/A/A triplets each)

Each row is per draft, microseconds. A is median per-triplet mean of two old controls; B median candidate. Ratio is median per-triplet B/A (not necessarily ratio of separate medians), A/A is median max/min old wall. Wins strictly B < average A. CPU only ratios with all three nonzero ticks; under ~4ms per batch schedstat frequently zero, not precise, marked n/a if fewer than 9 valid triplets. Full exact CSV retained.

| Case | Phase | A wall µs | B wall µs | paired B/A | A/A | wins | CPU B/A (9 valid) |
|---|---|---:|---:|---:|---:|---:|---:|
| gif4-same | admit | 0.894 | 15.043 | 16.820 | 1.713 | 0/9 | n/a |
| gif4-same | preview | 211585.172 | 38401.956 | 0.167 | 1.181 | 9/9 | 0.164 |
| gif2-same | admit | 0.323 | 3.648 | 12.841 | 1.327 | 0/9 | n/a |
| gif2-same | preview | 83610.103 | 44715.357 | 0.365 | 1.219 | 9/9 | 0.333 |
| gif1 | admit | 0.154 | 0.158 | 0.996 | 1.026 | 5/9 | n/a |
| gif1 | preview | 28981.409 | 28826.920 | 1.009 | 1.234 | 4/9 | 1.076 |
| gif4-different | admit | 0.609 | 0.780 | 1.132 | 1.138 | 2/9 | n/a |
| gif4-different | preview | 194795.820 | 165798.028 | 0.850 | 1.228 | 6/9 | 0.857 |
| png4-same | admit | 1.511 | 2.268 | 1.372 | 1.248 | 1/9 | n/a |
| png4-same | preview | 36939.835 | 8768.700 | 0.226 | 1.161 | 9/9 | 0.231 |
| png4-different | admit | 1.746 | 1.956 | 1.009 | 1.417 | 4/9 | n/a |
| png4-different | preview | 32211.757 | 31198.384 | 0.908 | 1.046 | 5/9 | 0.898 |
| small1 | admit | 0.207 | 0.230 | 0.891 | 1.181 | 5/9 | n/a |
| small1 | preview | 10.034 | 9.774 | 0.974 | 1.327 | 6/9 | n/a |
| small4-different | admit | 0.637 | 0.672 | 0.968 | 2.004 | 5/9 | n/a |
| small4-different | preview | 37.043 | 37.770 | 1.009 | 1.207 | 4/9 | n/a |
| same-name-different-length | admit | 0.247 | 0.221 | 0.888 | 1.469 | 5/9 | n/a |
| same-name-different-length | preview | 11.523 | 12.965 | 1.192 | 1.187 | 2/9 | n/a |
| same-name-late-different | admit | 360.026 | 750.863 | 1.957 | 1.546 | 0/9 | n/a |
| same-name-late-different | preview | 882.824 | 1092.588 | 1.307 | 1.103 | 1/9 | n/a |

## Decision

HOLD: legal equal-name+equal-length late mismatch incurs repeated complete comparisons at the foreground admission boundary. Admission 360→751µs, paired1.957, 0/9 wins, and the combined actual decoder phase 883→1093µs, paired1.307, 1/9 wins with identical 4 decodes. Small unequal-length actual decoder phase paired1.192, 2/9 wins (short CPU accounting not reliable). The recorded large conditional memory and decoder win is real, but strict ordinary-path gate fails. No app/native measurements or patch count. Abandon this V2; future design needs bounded identity work rather than a threshold trick.
