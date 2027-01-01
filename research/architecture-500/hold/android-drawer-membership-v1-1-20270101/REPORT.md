# Android session drawer: reusable membership V1.1 — measured HOLD

Base: `854c3c1022ac65a47490c54f8f517e0c83bd65e6` (Proteus-android). Product proposal touches only `gpui-lab/src/session_catalog.rs`. No pins, contracts, or application branches changed. Product candidate SHA-256 `8d777b7d19caaca79035ca813f29e41710ebbe2b691d9d14829e02921f00349d` remains parked.

## Hypothesis and result

Keep immutable membership (live/archive indices and per-project boundaries) separate from presentation. Share it between successive layout owners for the same catalog/query rather than repeating filtering and allocation on each fold, More, archive disclosure or selected-row change. Keep the existing stale-layout and control-epoch fences. This removes substantial warm work, but creates additional cold metadata and extends membership ownership after presentation retirement. **HOLD: not accepted and not counted.**

Actual host release phase: exact old and candidate session catalog source compiled into the same phase ELF for timing, and separately linked counting ELF. The fixture uses Linux host `Arc<str>` cards instead of actual GPUI `SharedString`; not APK/device/native GPU validation. 62 independently listed scenarios, five complete structural snapshots for each A/B comparison per ELF (310 each), plus 11 edge snapshots and five flags per ELF. Edge includes same-length catalog replacement, badge-only refresh, rename/query changes, stale callbacks and host replacement. All parity passed. 1,674 System timing children (nine balanced A/A/B triples per case), 372 counting children (three matched A/B pairs per case), 2,046 total with all 62 checksums equal, zero child failures, no stderr or cleanup errors. No timing rerun. CPU values below are actual process CPU per operation, medians of nine pair-local A means and nine B samples; paired percentages are median B/A ratio. For each pair, two A controls are balanced across the three positions with one B. Requested heap peaks are above each prepared baseline, not sampled PSS.

| Scenario | CPU A → B per operation | Requested extra peak A → B |
|---|---:|---:|
| 50k mixed warm fold | 675.903 → 0.871 µs (−99.9%, B below both A in 9/9) | 591,420 → 1,556 B |
| 50k mixed warm More selected | 1,760.966 → 567.978 µs (−67.4%, 9/9) | 577.56 → 1.52 KiB |
| 50k mixed warm selected change | 2,090.491 → 648.806 µs (−71.0%, 9/9) | 577.48 → 1.44 KiB |
| 50k dense-query fold | 7,352.260 → 0.748 µs (−100% rounded, 9/9) | 577.56 → 1.52 KiB |
| Eight held old layouts, 50k archive disclosure | 877.902 → 0.807 µs (−99.9%, 9/9) | 4,730,688 → 11,776 B |

Held-eight absolute timed logical live bytes: 14,601,084 → 10,472,340 (−4,128,744 B); baseline-adjusted sampled PssAnon −3,248 KiB. Strong warm gain is real in this fixture, not a whole-app speedup.

## Why the candidate fails

* Cold 50k mixed singleton-project catalog: 2,958.733 → 3,232.129 µs/op (paired +10.3%; B slower than both A in 5/9). Requested extra peak 6,357,096 → 7,405,720 B (+1,048,624). Sampled PssAnon absolute 20,412 → 22,084 KiB (+1,672) at timed, retired and released, with identical 15,708 KiB before. All-match singleton has the same +1,048,618 B requested peak and +1,672 KiB PssAnon. Sparse singleton has +8,236 B requested peak; unfiltered no-archive sentinel control avoids this extra cost. No assertion of leak: after explicit drawer drop, requested live returns to equal baseline, while heap pages can stay resident.
* Ordinary cold controls are not neutral: 200 mixed 2.504 → 2.791 µs/op (paired +10.6%, 5/9 slower than both A), requested extra peak 3,816 → 4,120 B, 16,000 → 24,000 allocation requests over 4,000 rounds. Cold one archived paired +7.2% (6/9), one archived all-query +6.8% (6/9), 20 ordinary all-query +6.0% (6/9), 20 ordinary sparse-query +6.5% (4/9). Controls have small absolute CPU deltas but consistently adverse requested memory; no broad cold improvement can be claimed.
* Late lifecycle: after invalidating presentation and dropping old callbacks, the still-live drawer intentionally owns membership. For normal 50k mixed fold, absolute requested live 9,870,426 → 10,460,594 B (+590,168); held-eight 9,870,345 → 10,460,513 B (+590,168). Baseline-adjusted sampled PssAnon after retirement +352 KiB for usual mixed fold and held-two, +160 KiB held-eight. Cold singleton mixed absolute retired live 13,986,827 → 15,625,315 B (+1,638,488). After explicit drawer invalidate/drop, respective requested live matches A exactly: 9,870,329 B, 9,870,332 B, 13,986,814 B. Candidate does not leak through owner destruction, but extends anonymous/logical memory retention through normal owner lifetime.

No native Android/APK or application-wide speed/memory claim. Preserve as an architectural negative; no retuning or product promotion.

## Evidence identities

- Complete receipt SHA-256 `e1e63c5a0884a564b27101d3cbaf8211d2412171a62e63a55b7376f3cde11ba1`.
- Measurement plan SHA-256 `b2916122fddf7993df579f369342923c1ba4e4855b8685cabdc2476f3bff8245`.
- Raw records 3,065,917 B, SHA-256 `ad0e4b17c426c3bd37759df3bed4efba8e8ba5988731b2795757f10971be7420`.
- Parity receipt SHA-256 `5322fce4c1fdcc141a2813e2f8e02d62640d6060ba4e12887fca60fe41bbc0e5`; both System and Counting stdout rosters/outputs identical.
- Manifest SHA-256 `f2f9e8c5442441036548108223c00223bfdc17c4c57de59978c6f63cb59e1474`; all 19 source/guard identities, 26 crate archive identities and 44 linked artifact file identities independently checked.
- Actual V1.1 fixture 21,086 B SHA-256 `44953a80ea04888d70fbd8f53c0caa9fe0f143d180e86ccce6b9fc56066256c3`; original V1 fixture 17,909 B SHA-256 `73f06155c56c1ebb7fff6eedb20f74f3675e7788d76d7e7058f8da027cc2b4f7` untouched.

## Public evidence

This report and all 62 case aggregates are published. Original raw 3,065,917 B and complete/plan/parity receipts remain retained; exact SHA-256 identities above. No raw machine-specific files, executable, dependency files, or product patch are included. This experiment remains parked, not counted.