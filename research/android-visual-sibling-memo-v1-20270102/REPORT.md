# Android expanded-group visual indentation: sibling memo V1
**Isolated direct-search phase GO; production/native acceptance HOLD.** Draft evidence, not an accepted product patch. No execution, permission, sandbox, security, agent, runtime, or IPC behavior changes.

## Baseline, candidate and evidence identities
- Android baseline `5abc0eed3b85dd504965d51273768bc313cac695`.
- Product `gpui-lab/src/transcript_actions.rs`: original blob `0a4cf917da9b69d4b670565e1edeb3a8531ba535` → candidate blob `87ad301e1b508a95227b78b16ff5ca3e949f5c44`.
- Product `gpui-lab/src/ui/transcript.rs`: original blob `2e25a6c0c06f0b050bd5feb41c51d4f73b2423df` → candidate blob `142b48e9feae4cf88c7a46ece31581b0e0345c30`.
- Candidate package path: `android-tool-depth-sibling-memo-v1-5abc-source/candidate.patch` (11,913 B), SHA-256 `9eb968dac4fb6dc4b2935a4d74ef15ff89241cdf947e08e0b1facdbe343951a5`. Exact forward and reverse application to both original source files independently verified in memory.
- Exact extracted memo source SHA-256 `7cc6d3987d957fc5a0a42783f1fef659232d7e21238cfc1721048199903eb19e`; direct-source fixture SHA-256 `b78fbbde5663d8067f8d71c41b7472e429c7bd3a496ca24c942635c39fdba249`; fixture manifest SHA-256 `672aa308521a5965d2eb397fa2350ca3538f69a83136246b7ea974bb92cc329c`.
- Actual optimized fixture ELF 4,532,568 B, SHA-256 `fa5362932aa0e314986c1e15d2d5a9169c96772e00188918b5b91f8baff57508`; build argv SHA-256 `7208c6da563d9ce60b90eaa53082089a29788524e48352cd159bbaa69bca4358`. Rust 1.100.1 (20ddd0171), LLD 23.1.5, opt-level=s, panic=abort, codegen-units=16. Empty build stderr/stdout.
- Roster SHA-256 `e85e6ebefea3ffefac523b747725b1b27ecf5157c6f56d1494f6633fb765591f`; parity SHA-256 `378289f35700d578d647e8bcefb2de06d4a1d20b3eb96a7161c8845fe72bd85f`. Fresh 25 scenarios / 23,453 exact direct-result traces and 740 arbitrary floor/order boundary queries; independently regenerated entire roster/parity checksum output from source shapes and original scalar parent semantics, byte-identical.
- Runner SHA-256 `3f3bdd87125b76ed44459c16d43bef0c8b0ba4e6dff70175024f1974a6d46709`; plan SHA-256 `17ae6eb7555bd597d410ceba2a04614a7ce2bf5256e1f985819cc2da441e93b0`; clock receipt SHA-256 `3558a1ce0313ee968abe05448a01ce8e3a96d24094b070ec7cdd3b078a4bc1b1` (true process CPU preflight delta 102,509,714 ns).
- Raw measurements 773,068 B, SHA-256 `5d59211a2e70e7ea0029c43a321bbb1febc24e4abbc15d004a26e9a60ae50133`; completion SHA-256 `ddc8c885da623b138cc913222ffb91a33d7b917db1aa0fe3addc4adcb47ed8bb`.

## Problem and design
An expanded visual row group asks for each member's visual indentation. The original direct-parent search scans backwards up to a fixed 512-row floor, stopping at a User boundary and choosing the nearest opaque ID match. Repeated siblings sharing one parent repeat the same scan. Candidate uses one local stack Option<ParentProbe> per expanded group, never a permanent index. Parentless rows never search; an adjacent match or User seam follows the original immediate comparison. Only otherwise, a cache hit requires the same parent ID, exactly consecutive current row and no-earlier floor; the extra row was already checked as neither matching nor a User boundary. A previous hit below the later floor becomes None; a previous miss remains missing. Any gap, different ID or earlier floor falls back to the original scalar search (excluding the just-inspected adjacent row). Ancestor lookups up to four levels keep original scalar search and fixed initial floor. The visual disclosure predicate is unchanged. Candidate does not change execution, authority or tool state.

Source-operation illustration: parent at row 0 with 99 sequential siblings gives 4,950 original row-ID comparisons, approximately 100 new row-ID comparisons plus 97 memo-ID comparisons. For 512 siblings, 131,328 → approximately 513 row-ID comparisons plus 510 memo-ID comparisons. These are source counts, not CPU instructions, observed production frequency or frame timings.

## Isolated method and machine-code evidence
The fixture extracts actual memo and original scalar reverse-range comparator verbatim. Projected Row contains only the fields read by direct search (opaque String id, role, optional parent layout); it uses VecDeque and actual String equality. It is **not** the complete product Message layout and does not implement ancestor/disclosure behavior or GPUI. No fake runtime, tool execution, permission, or network behavior is included. Actual host Thread parity tests from candidate are separately planned (three tests, 1,667 depth comparisons +526 direct assertions), not run. Real Android UI target also not compiled.

Actual timed A/B wrappers are separate (389 B/392 B). The original helper is 81 B and reverse iterator 344 B; memo direct helper 384 B with separate 344 B fallback iterator. In actual code B tests User and adjacent ID before memo; consecutive/floor/ID hit filters stored parent and returns without calling the fallback scan. No heap allocation calls in that helper. The B helper's stack reservation and saved registers differ from A; nominal memo type is 48 B (not actual stack frame or RSS). Mixed fixture .text 260,851 B is not native product binary size.

25 cases × nine balanced AAB/ABA/BAA triplets = **675 complete system records**. All actual row order, rounds, counts, checksums, protocols, process clock positivity, status, empty stderr, cleanup and pinned source/ELF/runner identities independently matched. Paired CPU and wall change = median of B / mean(A1,A2) − 1 across nine triplets. CPU absolute ns are separate side medians per group projection; CPU wins/9 means ratio<1, adverse/9 means ratio>1.05; A/A spread is median abs(A1−A2)/mean(A1,A2).

**2,700 PSS snapshots**, before/timed/retired/released for every record, all observable. Table reports median sample-relative Pss_Anon delta from before in KiB, not sampled-between-handshakes peak or whole app. All 25 scenarios have equal median deltas on both A/B after each phase. Large negative release values reflect dropping fixture input pages, equal on both sides; no claimed RAM improvement, retained leak fix or allocator counts.

## Complete measured scenario aggregates
| Case | CPU median ns A→B | Paired CPU Δ | Wall Δ | CPU wins/9 | >5% adverse/9 | A/A spread | Anon Δ timed KiB A→B | Retired KiB A→B | Released KiB A→B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| empty | 4.9→5.0 | +7.7% | +3.8% | 3 | 5 | 6.6% | 0→0 | 0→0 | 0→0 |
| parentless-8 | 20.0→18.2 | -15.8% | -12.7% | 7 | 2 | 15.3% | 0→0 | 0→0 | 0→0 |
| parentless-100 | 196.2→175.4 | -18.6% | -15.1% | 8 | 0 | 14.9% | 0→0 | 0→0 | 0→0 |
| parentless-4096 | 8041.8→7302.1 | -10.4% | -10.3% | 8 | 0 | 6.8% | 0→0 | 0→0 | -228→-228 |
| parentless-layout-100 | 198.0→188.2 | -6.3% | -5.7% | 8 | 1 | 9.9% | 0→0 | 0→0 | 0→0 |
| parentless-layout-4096 | 7673.4→7535.4 | -3.2% | -3.4% | 5 | 2 | 5.5% | 0→0 | 0→0 | -228→-228 |
| adjacent-8 | 85.0→53.8 | -35.5% | -35.5% | 9 | 0 | 7.0% | 0→0 | 0→0 | 0→0 |
| adjacent-100 | 1113.4→750.6 | -31.1% | -31.2% | 8 | 1 | 7.4% | 0→0 | 0→0 | 0→0 |
| adjacent-512 | 5600.1→3508.4 | -37.1% | -37.3% | 9 | 0 | 7.4% | 0→0 | 0→0 | 0→0 |
| adjacent-4096 | 45867.8→28747.8 | -36.1% | -36.4% | 9 | 0 | 5.5% | 0→0 | 0→0 | -228→-228 |
| siblings-16 | 595.7→169.6 | -71.3% | -71.5% | 9 | 0 | 7.8% | 0→0 | 0→0 | 0→0 |
| siblings-100 | 20794.6→1097.7 | -94.7% | -95.1% | 9 | 0 | 2.3% | 0→0 | 0→0 | 0→0 |
| siblings-513 | 524588.0→5800.2 | -98.9% | -99.0% | 9 | 0 | 9.4% | 0→0 | 0→0 | 0→0 |
| siblings-514-floor-cross | 515481.8→5898.5 | -98.8% | -98.9% | 9 | 0 | 3.7% | 4→4 | 4→4 | 4→4 |
| siblings-1024 | 1560324.8→12267.8 | -99.2% | -99.3% | 9 | 0 | 3.2% | 0→0 | 0→0 | 0→0 |
| siblings-5000 | 10040493.2→58302.9 | -99.4% | -99.5% | 9 | 0 | 3.8% | 0→0 | 0→0 | -276→-276 |
| distinct-100 | 9889.5→9965.5 | +1.1% | +1.1% | 3 | 3 | 3.2% | 0→0 | 0→0 | 0→0 |
| distinct-512 | 249609.9→244397.2 | -2.4% | -2.4% | 7 | 1 | 2.5% | 0→0 | 0→0 | 0→0 |
| alternating-100 | 20020.5→20194.4 | +2.2% | +1.3% | 3 | 2 | 2.5% | 0→0 | 0→0 | 0→0 |
| alternating-1024 | 1534360.0→1538920.4 | -3.7% | -3.9% | 7 | 0 | 3.1% | 0→0 | 0→0 | 0→0 |
| unique-miss-100 | 12117.3→12394.0 | +3.1% | +4.7% | 4 | 4 | 7.3% | 0→0 | 0→0 | 0→0 |
| unique-miss-512 | 291971.6→299915.6 | +2.2% | +1.6% | 3 | 1 | 3.1% | 0→0 | 0→0 | 0→0 |
| random-100 | 9920.3→9294.9 | -5.5% | -5.6% | 8 | 0 | 4.4% | 0→0 | 0→0 | 0→0 |
| random-1024 | 666244.4→653801.9 | -3.2% | -3.2% | 6 | 0 | 2.8% | 0→0 | 0→0 | 0→0 |
| duplicate-user-boundaries | 156.3→124.9 | -21.8% | -21.8% | 9 | 0 | 14.9% | 0→0 | 0→0 | 0→0 |

## Outcome and next truthful gate
Target gains are strong in the projected direct-search phase: 99 siblings 20.79→1.10 µs (~18.9×), 512 siblings 524.59→5.80 µs (~90.4×), 4,999 siblings 10.04→0.0583 ms (~172×), all nine CPU groups win; floor-cross and 1,023 siblings also improve substantially. The grouped workload is synthetic, actual production size distribution and repaint frequency unknown. Adjacent groups improve approximately 31–37%; random and duplicate/User controls improve. Distinct/alternating/missing ordinary nonempty controls remain under +5% paired median CPU and wall adverse. Unique miss100 +3.1% CPU/+4.7% wall is nearest ordinary limit. Empty synthetic group +7.7% CPU paired (5/9 >5%), +3.8% wall, approximately 4.9→5.0 ns absolute medians with A/A6.6%: disclose, but no actual empty expanded visual group is rendered and this is tiny absolute cost. Pss_Anon deltas unchanged; no whole-app speed or memory claim.

Phase GO, product HOLD. Before acceptance: run actual host Thread parity tests (`cd gpui-lab && CARGO_BUILD_JOBS=1 FORGE_JOBS=1 ../scripts/forge test --locked --lib transcript_actions::depth_memo_tests`) using repository dependencies; this covers real ancestry/disclosure but not the Android-only UI module. Compile actual locked Android ABI with project native.sh/Forge 0.1.4/Rust1.100.1 target std/NDK23.2.8568313, measure real expanded groups, indentation/disclosure parity and ordinary frames on dedicated Android device/emulator, and verify real workload/repaint frequency and memory/CPU. Native dependencies and device were not established on this host. Do not publish as accepted or count against optimization goal absent these gates. No new execution, rerun, product mutation or publication for this report.

