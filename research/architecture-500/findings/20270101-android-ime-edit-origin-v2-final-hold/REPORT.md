# Android IME edit-origin V2: final measured HOLD (2027-01-01 UTC)
V2 was one minimal follow-up to measured V1.1 HOLD. Both variants are rejected under the ordinary-path gate. No further tuning, repeat, native run or numbered patch count. This is exact standalone Linux-host source phase evidence only (no APK/device/JNI/GPUI/whole-app or RAM/PSS result).

## Source and reason for V2
Actual Android main base `2bee191c3fa581e07a4e601913272ae873f3b685`, `gpui-lab/src/draft.rs` clean blob bffde820e75d5b379253216fd5036e82f47ab34b, Cargo.lock blob2a89a671bf0d3a3487a1bd308a50a9f9f1068160. Actual Java `ImeInput.java` emits old UTF-16 replacement/new selection and mark. Existing #1347 shares post-edit nearby selection/mark traversal, candidate reuses proven old edit byte/unit origin if unchanged prefix and all new endpoints bounded. Existing #0904 byte-tail shortcut and #1347 fallback remain exact; no persistent state, cache or wire change. V1.1 long target gains were significant, but short composition regressed +5.39% paired CPU/+4.62% wall. V1.1 actual compiler emitted a separate normal edit wrapper with additional prologue/tail jump to `edit_resolved`. The only V2 product difference relative to V1.1 is `#[inline(always)]` instead of `#[inline]` on `edit_resolved`, intended to restore ordinary monolithic code generation. No threshold, body, test, source extraction or fixture changes except that annotation. Independent exact source peer approved 5 strict forward/reverse hunks for both clean/composed representations.

| Source identity | SHA256 / Git blob |
|---|---|
| #1347 dependency patch | 142d3c7604f8f66c29bd856f45b387f3adeba6aa45089d10354a3321559320fb |
| Baseline #1347 full source | 5967bd9be8fe94949c1cdad3c65a971d10ff516aa8d0b5c4e56e484b0379abbe / 2ac0896fde0c810299463baeaa3434fe847a3391 |
| V2 clean patch | 446507f8726f4a2040b80f7d35576e4509442688418701de366ce310fa06f726 / 43e2dd3510c530e6f37a302b51be0d5e9a4f080c (12,933 B) |
| V2 clean post | a9e8b80bc9c027b342c1712e2f7c02be7e0c6efb2528b8903e5545f6dc400a37 / 7472b5be925d7986881be9585c3bea90cd182f3b |
| V2 composed patch | 09cbcdc04570476d797c60bea24945f4026683ecc6c3b83949993549e08b68ea / bb1e45b3af00a7039fdb11eda711896886d8cd02 (12,114 B) |
| V2 composed full post | efe764d253a292933413f184d9b0937f254b9db4bc3e9c368831115e6262252e / 03380c3ea689b951059a686c38cf8728ff708762 |

## Actual phase build and method
Actual Rustc1.100.1 commit20ddd01716a87c0fcf06ae4752d85a4abc15bcdf, x86_64 Linux, edition2024, opt-level=s, panic=abort, CGU16, System allocator, one same-ELF old and new timed paths. Exact full Draft's std-only reachable subset, only unrelated grapheme import/navigation excluded, no stubs or mismatched Unicode crate. Actual two prebuilt packets restoring initial text, one warm pair outside timing, full post state including text capacity, selection/reversal, mark and text revision checked; typed pointer/ownership not claimed. Same 14 cases ×9 balanced A/A+B triples =378 fresh timed invocations on CPU5 plus 15 parity lines (all 14×32 pairs and 30 edge controls passed). All378 CPU+wall samples ≥20ms and CPU≤1.10×wall+1ms; zero invalid. Exact379 own groups clean, 140.106 s suite. CPU from thread schedstat, wall monotonic, normalized per actual packet. Per case old median is median(A0/A1 mean), new median is median(B); paired delta is median trial B/Amean-1, A/A is median absolute A0-A1/Amean; W/L counts B below/above both A observations. All cases predeclared.

| Artifact | Bytes | SHA256 |
|---|---:|---|
| draft-old.rs | 25498 | 23f238cd6b475e6144ba4f9d3489266c047a5daffbd062ed1a839598c358eda7 |
| draft-new.rs | 29241 | 6b70a0b4b969d38733e600eb9441309a3d733670f029f96331573425774485b5 |
| fixture.rs | 9438 | 1c981240e6762ee14d66f7d72033a209dd4bcc6fba5985006aff2b4032e8e2ba |
| guarded-build.py | 11280 | d24f50ea203157f5e2b5ff98c44c5a3e5feb52b7815836499e9e86e8c3e864b6 |
| run.py | 13286 | a81f9d295982c83b22809a6d6a412542f51092c22a4650a14fefabe528d9f78f |
| phase_supervision.py | 5438 | 537ecf995264b83c18c58e92bcff0090811a82622eec13eb12ea96e1f07f479a |
| ELF identity only | 4564240 | af11e8c92c66ee117bacc9596aad10c97350356f0ae8eb1adac1821d2c768866 |
| build receipt | 20771 | b0094e03675cbff43dc9d15d73c6e9cb45d94732cfac41332c9fb96eae5a49ef |
| disassembly | 310787 | 84ed5b7b22619f3e96618e7c6ff70326b9e8c763f3c95c261a609821ac4397fc |
| primary manifest | 3582 | d86db4ea7d644419015ee12d209368887113497e57614e3b5b3f5087f971cbf9 |
| raw.csv | 37145 | 6ba1db34ca48b299169ec0853a3c08e45fe5b34664396df36145795119de4186 |
| parity.log | 894 | 818c36a8ff262ca3ecdc18260aa7c3d29f76b9c249a2d8e5830fc2d8d5b5d87f |

Parity.log is byte-identical to V1.1. Independent rehash of actual source/receipt/logs/ELF and raw timing/trial order/checksums, all valid. Prior V1.1 artifact identities: primary manifest2646b4cb38d4cfbbe4f6e93ca62441d2e998e94c114d2874e35fcf01c297c1b0, raw9c019466056bb56d0012a05c1384f329f54b821b74cd94683dbecb2fce216f45, same parity.

## Actual compiled code, no DCE
Fresh link1.413s, 18/18 own WNOWAIT groups clean. `Lane::apply` both0x13 bytes, 3/3 normalized instructions identical; false proxy transaction both0x7ea, 611/611 instruction rows identical after lane/relocation/panic address normalization. **V2 ordinary edit monolithic old1be7a/new196e6 both0x21f bytes and 149/149 normalized instructions identical.** The standalone `edit_resolved` is absent: V1.1 extra wrapper/prologue is gone. Timed functions both0x822 bytes and actually invoke their own lane inside measured loop. True new branch calls `edit_proxy_from_origin` from192b1 to192f6; original coordinate mapping `from_utf16_ranges` at19335 and inline mutation replace_range193f4/shrink1943e; suffix base pointer/length and actual UTF-16 endpoints adjusted at1950e–19534 before selection/mark calls1953a and1957c. The target is actually compiled and traverses the shortened suffix. Normalized instruction equality is not address/cache/branch predictor equivalence or causal performance proof.

## Full measured results (ns per actual proxy packet)
| Case | CPU med A→B | CPU paired | CPU A/A | CPU W/L | Wall med A→B | Wall paired | Wall A/A | Wall W/L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| short-commit | 126.22 → 133.36 | 6.67% | 3.58% | 0/6 | 128.89 → 134.25 | 3.79% | 1.12% | 0/7 |
| short-compose | 176.98 → 191.45 | 8.18% | 5.41% | 0/7 | 176.47 → 193.71 | 6.80% | 3.45% | 0/8 |
| short-selection | 85.00 → 82.49 | -1.09% | 5.74% | 5/2 | 86.06 → 84.26 | -1.77% | 4.94% | 3/2 |
| mixed16k-commit | 7446.68 → 3828.41 | -49.91% | 2.98% | 9/0 | 7478.67 → 3805.90 | -49.57% | 2.39% | 9/0 |
| mixed96k-commit | 42398.52 → 21086.73 | -50.03% | 3.61% | 9/0 | 42629.09 → 20937.70 | -50.48% | 3.30% | 9/0 |
| cjk96k-compose | 42911.63 → 21880.70 | -49.51% | 3.25% | 9/0 | 43241.59 → 22431.76 | -49.40% | 4.51% | 9/0 |
| mixed96k-compose | 43969.20 → 22284.80 | -48.54% | 2.11% | 9/0 | 43999.84 → 22160.82 | -47.84% | 1.97% | 9/0 |
| mixed96k-earlier-mark | 41996.54 → 43200.51 | -0.18% | 3.21% | 2/4 | 42098.38 → 43311.64 | 0.54% | 2.42% | 2/5 |
| mixed96k-far-selection | 21198.35 → 21301.59 | 0.02% | 3.78% | 2/4 | 21373.39 → 21392.73 | -0.74% | 4.19% | 4/3 |
| mixed96k-selection | 21280.38 → 21598.23 | -0.24% | 3.66% | 1/2 | 21564.68 → 21384.20 | -0.07% | 2.51% | 1/3 |
| ascii96k-tail | 1132.22 → 1099.68 | -2.59% | 5.58% | 3/2 | 1153.45 → 1120.00 | 0.69% | 1.90% | 3/5 |
| ascii96k-middle | 4456.85 → 2127.48 | -50.07% | 5.17% | 9/0 | 4410.82 → 2202.92 | -49.97% | 6.00% | 9/0 |
| cjk8191-commit | 11042.88 → 11029.82 | 0.70% | 2.75% | 1/4 | 11102.36 → 11240.61 | 0.47% | 3.14% | 1/3 |
| cjk8192-commit | 10844.31 → 5552.00 | -48.47% | 1.24% | 9/0 | 10855.09 → 5586.26 | -48.37% | 0.82% | 9/0 |

All six targeted long-draft cases retain strong CPU gains about48.5–50.1%, 9/9 below both A samples in both CPU and wall. But ordinary short commit CPU126.22→133.36ns, paired+6.67%, A/A3.58%, 6/9 above both; wall128.89→134.25ns paired+3.79%, A/A1.12%,7/9 above both. Short composition CPU176.98→191.45ns, paired+8.18%, A/A5.41%,7/9 above both; wall176.47→193.71ns paired+6.80%, A/A3.45%,8/9 above both. Neither ordinary mutation case wins any triple. Selection-only remains neutral. Wide fallback controls remain within observed spread. Across independently linked V1.1 and V2 ordinary short composition direction persists despite restoration of ordinary function body. Absolute A/B times across separate runs/ELFs are not comparable as a speed change; use paired values within each.

**Final HOLD / STOP mechanism.** Ordinary common composition/commit regression is not justified by rare wide-draft wins. The causal source is not established now ordinary machine bodies match; code layout/cache effects are plausible but not proven. No further annotation/threshold tuning, no timing repeats, and no native run. Exact full-Draft module host semantic preparation (49 baseline tests, 50 candidate, pinned UnicodeSegmentation1.14.0) remains unexecuted; it cannot overturn ordinary performance HOLD. No claim of whole-application, device, or memory effect.
