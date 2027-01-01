# GPUI retained hover snapshot sharing V1 — HOLD (negative result)

Desktop base: `974853f7a45199cf23392125ac091ec6c25a94cc`. Product file: `vendor/gpui-fast/src/fast/retained.rs`. The proposed change shares one immutable reference-counted snapshot for equal leaf/all-own hover reads; nested subtraction and deferred append semantics are unchanged. Product patch SHA-256 `8eb08a0716200377653ff94751be6248f8d5eb0fce04bb23adc195a2f5fae67f` (8,640 bytes), pre/post Git blobs `a8225743494aeadc55db655ec02a1223dbf11d98` / `bba44e7645fc22f3e6b7636f54093c679b2b1df5`.

## Measurements

An isolated, safe Rust ownership fixture used two independently linked System/Counting configurations; Rust 1.100.1, opt-level 3, LTO off; actual old/new field assignment order. It does not measure full GPUI rendering or production LTO, real GPU performance, FPS, full-app memory, or application startup. A/A+B balanced timing triples and fresh-process memory observations were recorded. All 26 parity cases agreed in both binaries; all 497 primary processes completed with clean receipts (702 timing rows, 468 memory observations). All requested live allocations returned to the appropriate pre-seed or cycle baseline after drop. No requested peak increase; sampled normalized anon/RSS/HWM nonincrease; one late PSS +2.5 KiB remained within A/A spread of 5 KiB.

| Primary scenario | CPU median A→B | Paired CPU change | Combined requested peak above pre-seed A→B | Allocation requests A→B |
|---|---:|---:|---:|---:|
| 1,024 × 64 held leaf snapshots | 800.3→329.8 µs | −60.17% | 2,130,944→1,064,960 B | 3,072→1,024 |
| 1,024 × 64 prior-frame replacements | 868.8→349.1 µs | −59.01% | 4,260,864→2,129,920 B | 6,144→2,048 |
| Ordinary begin+finish, one entry | 86.6→39.5 ns | −56.75% | 144→48 B | 5→2 |

The first two scenarios' late sampled anonymous memory above pre-seed was 2,144→1,088 KiB and 4,284→2,172 KiB respectively. These are phase-local process observations, not an application total or full allocator RSS peak.

One independent same-System-ELF repeat was specified in advance for four borderline ordinary cases, with identical case parameters and order, no tuning, and every original observation retained. Five repeat processes completed, yielding 108 new timing observations and 216 pooled untrimmed records across the four repeated scenarios.

| Ordinary control | Original paired Δ | Repeat paired Δ | Pooled paired Δ | Repeat/pooled above both A controls | Gate |
|---|---:|---:|---:|---:|---|
| Nested 64, disjoint, CPU | +18.815% | +10.764% | +12.762% | 6/9, 12/18 | HOLD |
| Nested 64, disjoint, wall | +18.818% | +10.782% | +12.768% | 6/9, 12/18 | HOLD |
| Nested 64, one gap, wall | +6.662% | +7.898% | +7.236% | 7/9, 14/18 | HOLD repeat |
| Nested 64, one gap, CPU | +6.656% | +7.448% | +6.883% | 7/9, 14/18 | Not formal HOLD (repeat A/A 8.441%) |
| Nested 64, zero ranges, CPU | +6.466% | +4.245% | +5.355% | 6/9, 12/18 | Not formal HOLD |
| Repeated deferred 32, CPU | +4.726% | −1.689% | +1.603% | 2/9, 8/18 | Not reproduced |

The repeat's disjoint CPU A/A spread was 4.068% and pooled 5.182%; all 18 paired CPU observations exceeded the required 20 ms sample-duration floor. The one-gap wall repeat A/A spread was 7.606%. The preregistered repeat gate rejects repeat adverse beyond max(5%, A/A spread) with at least 6/9 observations above both A controls, or pooled adverse beyond that threshold with at least 12/18 above both, at least 5/9 repeat above both and each phase's paired ratio above 1.05 (CPU duration criteria also apply). Disjoint nested control has no requested memory saving, and the ordinary-path loss is reproduced on both clocks. Do not claim the compiler branch or another particular mechanism is causal; the evidence establishes the regression, not its exact cause.

**Decision: HOLD; park this candidate, no tuning or native product testing/acceptance. No application repository edits, no accepted count increment.**

## Evidence identities (SHA-256)

- Product patch: `8eb08a0716200377653ff94751be6248f8d5eb0fce04bb23adc195a2f5fae67f`.
- V1.1 fixture: `10b1ae4f89518908f49e2ca598dccd9aca12acde63be9a4a26203036da803002`; guard: `9a49db5e352c607140192e25e352e9597bdcb182d3f7d021a7013131c6ca709f`; fixture manifest: `f2401488c478e24149bea310fa1e4670bc5bca9f4ce3ee555f2e19eaa3a058cd`.
- System ELF: `55e68ca3bb8ab7f533f1e9bdbd3211ce0c67e75eea11fa889fdc756d1785b29f`; Counting ELF: `ef0fa6b06439b3bcc715280555e0750318ac945d27b04966555fce643fb0a8db`; System/Counting link receipts: `9b30888c0d4a14296de60ffe1dda5ac33fe30063bd789c76e7f2eddda057186e` / `4060572f512fbe10fa7512388dec342e6cee7882e662f77b9a2e018216392943`.
- Primary completion receipt: `6085539eca216329a4ff61fe23fa21eac8e0febf6153973f0556b40ae4fedf49`; primary numeric summary: `6b599b0f3ce9376145a5a340b6752c4b11101ab2926075ca630f0b75a47fbdcc`.
- Repeat guard: `ea21dc137813309bb8bd1e6109e1d580357b3398afa3dfab7fe40e61da81bda6`; repeat completion receipt: `77f529d63ff88fac0778088872500eb887311fe6ef41dcb4bc12b9c19e591c55`; repeat numeric summary: `478de339e98039abecfba8a81eb23bb8826f4759a265399675017827435b7a2b`.
- Primary System and Counting parity stdout (identical): `9b8bad32619725101b8ccd4b7d5db4a43d34e7309e9058ee7c796acddda444fa`.

Independent verification checked all 1,492 primary raw evidence files and all 16 repeat raw files against frozen identities, actual link artifacts, 497 primary and five repeat zero-exit/clean receipts, every timed row, and recomputed all repeat/pooled aggregates directly from stdout.

Minimum safe DOT evidence package: this report plus the numeric primary and repeat `summary.json` files (under distinguishable primary/repeat names); optionally both sets of four prespecified ordinary `time-*.stdout` files for raw reproduction and the identical parity stdout. All contain local synthetic numeric metrics and no private workspace paths. Keep only cryptographic identities of full receipts and frozen manifests in the report; raw receipts contain absolute workspace paths and process environment. Do not publish raw receipts or executables. Preserve original stage artifacts untouched.
