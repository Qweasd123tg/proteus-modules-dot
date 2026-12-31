# GPUI dispatch hit-test witness V1.3 — strict HOLD

Source base Desktop 0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6; exact d8be13bd603ce4307ec108d38172403882690790 source blobs unchanged except root repositories.json Core pin. Product patch f7bceb03db73c934f28c5e6eb8ac2b6a9bab1fd6f83ed504841bca0d95ff61a8 / 12 hunks. V1.3 fixture (only two missing Debug imports relative V1.2) 1f299ff5d17295e6c21ec3a2c10515afc09b88872ac133f2dacd35f1b3315ff7. Exact pinned release fixture ELF 62c3858b6e727f3052c582dd85e9478b30cdae64c981444d54017de5b0f74dc9 (489,728 B), build receipt 398f610ee453bc9760fb7c4179c5f1e311bf17b78c721ea77389e7168c545971, authentic lock 8658ec1f35a8c0482d1bab44038c7482b485c99751e5197d99d002f65c8ebbd3, materialization 3a6c27c709119c575edbbfbcd077b54a3c87deb17013e6fa1d997cf9075dab24 and vendor manifest e6629336e7633dcf3a8412d980594624713ef118ac1867e676bfa9c7c5055bf9. Successful serial Rust 1.100.1 release, opt-level=s ThinLTO 1 CGU, genuine locked offline dependency closure. 22 metadata nodes, 20 effective tree nodes, 18 actual compiled package identities incl root, 24 artifact events. Actual compiler output confirms baseline and candidate separate step functions (0x21af8 / 0x219ef), same identical folded raw scan (0x22c96), candidate witness skip branches around raw pointer call/result drop+replacement. These are compiler diagnostics only, no hand assembly.

Phase result receipt SHA dd70f7795fd187f0824263c339b4501da209dcf70f6816d9457c139cbb23f32c; CPU5, resource minima workspace 15,891,070,976 B, tmp 5,225,631,744 B, effective memory 9,614,934,016 B. All 60 raw output/error hashes and byte counts verified; 30/30 supervised subprocesses exit 0 no stop. 29 cases × 72 exact step traces (2,088), raw IDs and hover counts identical, each candidate trace cross-checked against unconditional raw hit test. 783 timing rows = 29 separate case processes × 27 intra-process samples, nine balanced A0/B/A1 triples per case with rotated order. One separate parity process, 30 total; not 783 fresh processes. Reduced shell layout [Pixels, Point, Bounds, Hitbox, HitTest, WindowShell] A=[4,8,16,48,80,224], B=[4,8,16,48,80,232] B. No actual allocator/PSS, full app/event listener, rendering/GPU/Wayland/FPS or physical user timing measured.

## Decision

HOLD, not accepted or counted. Strong conditional raw-scan savings on large unchanged flat frames: 1,024 rows ×18-position burst CPU 4753.66→277.39 ns/event, paired ratio .058; 8,193 burst 36,695.38→1,864.24 ns, paired .055; 8,193 warm reused hit ~31,238.42→17.35 ns, paired ~.00055; mixed .321; clipped .057. All nine paired target samples better than both A controls. These are only raw hit-test/fixture frame-replacement operations; listener dispatch still unreduced.

Strict ordinary control failure: top-block8193-moved baseline actually stops after only one top blocker even on a large raw map. Paired CPU ratio 1.092 (+9.2%), wall same, 0/9 paired faster and 7/9 B above both A. Median paired baseline 49.85 ns/event, B median54.66, ~4.8 ns absolute. Median A/A spread2.4%, ratio~.995, evidence consistent. Outside256 paired CPU/wall1.082 (+8.2%), 1/9 faster, 8/9 B above both A; baseline17.23→18.65ns, ~1.4ns absolute, A/A spread3.1%. Under strict no-material stable ordinary regression, cannot accept V1 despite small absolute cost and conditional huge target. Other controls mostly within paired spread. No claim of live app degradation or verified frequency.

## Full matrix

Per group median baseline mean(A0,A1), median B (ns/event), median paired ratio B/mean(A0,A1), faster/above-both counts, and median symmetric A/A spread max(A0,A1)/min−1. Median ratio and ratio of medians need not coincide. Ratio <1 better. Rounded display only; exact raw rows attached separately.

| Case | CPU A→B ns | CPU ratio | CPU better / above both | CPU A/A spread | Wall A→B ns | Wall ratio | Wall better / above both | Wall A/A spread |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ordinary-empty | 19.99→20.01 | 0.9689 | 5/9 / 3/9 | 10.0% | 19.99→20.01 | 0.9689 | 5/9 / 3/9 | 10.0% |
| ordinary-one-moved | 51.79→50.24 | 1.0023 | 4/9 / 4/9 | 7.9% | 51.78→50.23 | 1.0022 | 4/9 / 4/9 | 7.9% |
| ordinary-eight-burst | 71.48→72.47 | 1.0139 | 4/9 / 4/9 | 5.9% | 71.47→72.53 | 1.0148 | 4/9 / 4/9 | 5.9% |
| ordinary32-warm | 168.81→166.75 | 1.0031 | 4/9 / 4/9 | 2.9% | 168.80→166.74 | 1.0031 | 4/9 / 4/9 | 2.9% |
| ordinary32-moved | 176.76→179.41 | 1.0105 | 4/9 / 3/9 | 2.4% | 177.48→179.38 | 1.0103 | 4/9 / 2/9 | 4.1% |
| threshold255-burst | 1135.49→1138.08 | 0.9899 | 5/9 / 1/9 | 8.8% | 1135.34→1138.04 | 0.9852 | 5/9 / 1/9 | 8.8% |
| threshold256-burst | 1215.01→71.60 | 0.0599 | 9/9 / 0/9 | 1.5% | 1215.72→71.56 | 0.0598 | 9/9 / 0/9 | 3.6% |
| threshold256-moved | 1220.23→1209.51 | 0.9986 | 6/9 / 1/9 | 5.3% | 1220.09→1218.34 | 0.9901 | 6/9 / 1/9 | 5.3% |
| catalog1024-burst | 4753.66→277.39 | 0.0584 | 9/9 / 0/9 | 2.8% | 4753.89→277.27 | 0.0583 | 9/9 / 0/9 | 2.8% |
| catalog8193-burst | 36695.38→1864.24 | 0.0547 | 9/9 / 0/9 | 3.2% | 36693.48→1862.69 | 0.0546 | 9/9 / 0/9 | 3.2% |
| catalog8193-warm | 31238.42→17.35 | 0.0005 | 9/9 / 0/9 | 2.9% | 31252.82→15.51 | 0.0005 | 9/9 / 0/9 | 2.9% |
| catalog8193-moved | 33408.94→31809.24 | 0.9835 | 5/9 / 3/9 | 6.1% | 33410.10→31827.91 | 0.9833 | 5/9 / 3/9 | 6.1% |
| catalog8193-frame-churn | 33276.23→32155.25 | 1.0096 | 4/9 / 3/9 | 8.3% | 33460.45→32156.52 | 1.0462 | 4/9 / 3/9 | 8.3% |
| catalog8193-mixed | 31602.22→10274.87 | 0.3209 | 9/9 / 0/9 | 4.8% | 32018.44→10272.83 | 0.3209 | 9/9 / 0/9 | 4.8% |
| clip8193-burst | 31285.71→1789.70 | 0.0572 | 9/9 / 0/9 | 2.2% | 31282.21→1786.43 | 0.0571 | 9/9 / 0/9 | 2.2% |
| top-block1024-warm | 59.13→4.91 | 0.0957 | 9/9 / 0/9 | 2.9% | 59.11→4.89 | 0.0953 | 9/9 / 0/9 | 2.9% |
| top-block1024-moved | 50.13→52.22 | 1.0335 | 3/9 / 5/9 | 3.4% | 50.11→52.21 | 1.0041 | 4/9 / 4/9 | 3.4% |
| top-block8193-warm | 49.28→4.72 | 0.0945 | 9/9 / 0/9 | 4.4% | 49.27→4.71 | 0.0942 | 9/9 / 0/9 | 4.4% |
| top-block8193-moved | 49.85→54.66 | 1.0920 | 0/9 / 7/9 | 2.4% | 49.82→54.65 | 1.0920 | 0/9 / 7/9 | 2.4% |
| scroll-block256-burst | 1098.40→69.10 | 0.0628 | 9/9 / 0/9 | 1.8% | 1098.10→68.96 | 0.0628 | 9/9 / 0/9 | 1.9% |
| spill1024-warm | 20992.37→7.58 | 0.0004 | 9/9 / 0/9 | 2.8% | 21050.85→6.89 | 0.0003 | 9/9 / 0/9 | 4.6% |
| spill1024-moved | 14854.46→14921.58 | 0.9969 | 5/9 / 4/9 | 4.1% | 14855.06→14920.15 | 1.0102 | 4/9 / 4/9 | 4.1% |
| outside256 | 17.23→18.65 | 1.0823 | 1/9 / 8/9 | 3.1% | 17.22→18.64 | 1.0825 | 1/9 / 8/9 | 3.1% |
| exit-reentry1024 | 2550.44→1275.48 | 0.5007 | 9/9 / 0/9 | 2.9% | 2550.67→1275.63 | 0.4999 | 9/9 / 0/9 | 3.0% |
| nonfinite1024 | 3969.16→3963.66 | 0.9967 | 5/9 / 4/9 | 3.6% | 3971.32→3963.30 | 0.9586 | 5/9 / 4/9 | 5.7% |
| native256-warm | 43.94→47.03 | 1.0089 | 4/9 / 3/9 | 8.4% | 43.94→47.01 | 1.0083 | 4/9 / 3/9 | 8.4% |
| native1024-moved | 102.35→104.12 | 0.9863 | 5/9 / 4/9 | 3.4% | 104.51→103.99 | 0.9863 | 5/9 / 3/9 | 3.4% |
| fractional32-edge | 171.01→171.85 | 0.9819 | 5/9 / 1/9 | 4.5% | 171.08→171.88 | 0.9819 | 5/9 / 1/9 | 4.5% |
| fractional1024-edge | 3931.64→1935.03 | 0.4887 | 9/9 / 0/9 | 2.7% | 3931.37→1934.86 | 0.4886 | 9/9 / 0/9 | 5.0% |

## Next architecture hypothesis (source only)

Cache admission based on actual expensive flat-hit traversal, not raw hitbox count alone. Existing reverse iterator remaining length at completion or BlockMouse break can certify visited range without a per-row counter; cheap top blocker results never eligible. Need proof same raw geometry, hover/scroll blocker, exact pointer/outside transitions, temporary popup hit-test, native composition and finalized frame invalidation. Avoid recomputing eligibility or writing absent witness on known cheap fallback; if source warrants, confine to typed real Scroll events with ordinary dispatch untouched. This is not a threshold tuning claim. New candidate requires independent source review and the full original ordinary/large/moved/top-block/outside matrix, no compile/timing yet.

Native current Desktop vendor test, real GUI gesture and device/GPU validation remain unrun; do not count V1, no product app branch edits. All old failed V1.1/V1.2 compile evidence and V1.3 success/raw phase preserved.

## Reproduction evidence layout

The accompanying source/evidence bundle can be staged with relative filenames: candidate.patch (unchanged V1 product), main.rs (exact V1.3 two-import fixture), Cargo.toml, pins.json, materialization.json, resolver-evidence.json and compile-evidence.json (observed resolver/compiler corrections, prior failures preserved), phase.py / run.py / materialize.py (source and guarded two-stage runner), summary.json (derivative of all 783 timing rows), raw/parity.log and raw/case-*.log plus all corresponding empty .stderr. Exact raw phase receipt SHA above; if sharing the normalized receipt, replace only machine-local absolute argument paths, explicitly label derivative and retain original SHA/file hashes. Source blob/hash proof remains in materialization.json. Host build-receipt likewise may be normalized to remove machine-local argv while preserving original SHA, toolchain, resources, artifact feature sets and all artifact/raw-log hashes. Actual artifacts/archives are not necessary to publish or upload; regenerate from authenticated exact locked dependencies and fixture. No user/session data in fixture or timing logs. Native/GPU tests remain unrun.
