# DOT #1421 — Desktop: validate staging catalog without constructing discarded typed entries

**Decision:** standalone phase and current Desktop native semantic gates PASS; accepted for numbered DOT publication. The native result is 48/48 selected local semantic tests, not a full application performance benchmark. The actual V1.2 fixture and release binaries demonstrate removal of the redundant indexed admission pass's per-entry typed materialization and filesystem checks. Final published read remains fully authoritative. No product pin, protocol, Core, runtime authority, or app branch changes.

- Base: `Proteus-harness/Proteus-desktop@0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6`; AGENTS Git blob `2ba36ac814f65b3e47ccbbf346c3a64173addcc7`.
- Candidate: 14,690 B, SHA-256 `cc260ac39b006bae6f2f958956011937f9dce492122ad299d94b25ae5f7b12ff`; Git object SHA-1 `70c43039bf3f74f17d924e4478e6681385cfe281` (the same bytes with Git's blob header). Product V1.1 only; phase guard V1.2 corrected one predicted feature after actual resolver validation without changing the fixture or product.
- Exact `src/catalog/schema.rs` c5e6f492… → 5d501515… and `src/catalog/git.rs` aa450aad… → cd65be31…; five strict forward/reverse hunks. Actual current Desktop lock SHA-256 `e34977e464854e86e78b91e4e5fef7c0ac5abcde0c9a5a0de0ff59f9b90a9b96`, unchanged.

## Exact independence and application

Standalone patch `1421-desktop-catalog-admission.patch` applies directly to the clean immutable Desktop base above. Current live Desktop main was reverified at `0e287c7d1f86ed5dc3e2bbc0a8591366e3b66ea6` after native completion. All two preimages, five strict forward/reverse hunks, two postimages and unchanged lock/manifests were verified in the actual hosted checkout and source-only materializer. No prerequisite patches. Independently enumerated 78 merged DOT PRs containing **all 118 accepted numbered Architecture-500 patches #1303–1420** and fetched their actual patch headers from immutable DOT main `50c6b57429b8f76a1654c3189b7af5846d14d965`; none touches either changed file. A further targeted review of 16 older merged catalog-related PR patch headers found no overlap. Two historical **open, unmerged** drafts (PR #984 index/skill dispatch and #1653 short Git-read polling) touch these paths; they are not prerequisites, and manually composing those alternative drafts requires separate rebase/revalidation.

## Architecture

The old refresh performs a complete canonical catalog read against the staging checkout before atomic publication, discards the result, and reads the published checkout completely again. The candidate first validates the same fatal schema header and each exact JSON Value (then releases it immediately); it omits only nonfatal entry-level typed construction, diagnostics, duplicate-entry checks and path checks from the discarded staging result. The published checkout still performs every canonical check. Legacy absent-index skill discovery uses the original full path on both sides.

Current official runtime index source bytes are the same actual Modules and Extensions indexes used by the fixture, 22 and 13 entries respectively. The two official admissions conditionally avoid 35 typed entry constructions and 210 path API calls in aggregate (source operation counts, not observed kernel syscalls). Large synthetic custom indexed catalogs are legal, not asserted prevalent.

## Actual source-linked phase

Fresh Rust 1.100.1 System and Counting optimized binaries share the exact 21 linked registry dependency packages/41 artifact files; independent authentication and post-link source/vendor verification passed. One retained synthetic fixture per scenario with separate staging/published subtrees; warm identical filesystem preflight outside measured phase. Timing records local admission or admission plus final canonical published read only. Nine balanced A0/A1/B triples per case. Percentages below are median paired new / mean(two old); ordinary and target consistently use CPU and wall, not external Git/HTTP execution.

| Case | Old → new CPU, admission | Paired admission | Old → new CPU, admission plus final read | Paired both |
|---|---:|---:|---:|---:|
| Actual example, 4 entries | 52.686 → 8.762 µs | −83.3% | 106.935 → 62.069 µs | −41.68% |
| Actual Modules, 22 entries | 573.673 → 65.129 µs | −88.90% | 1.149 → 0.646 ms | −44.75% |
| Actual Extensions, 13 entries | 346.483 → 39.982 µs | −88.59% | 776.297 → 429.104 µs | −42.55% |
| Ordinary one entry | 15.907 → 4.799 µs | −70.16% | 31.176 → 20.577 µs | −33.16% |
| Custom 256 entries | 3.529 → 0.303 ms | −91.17% | 6.869 → 3.847 ms | −45.57% |
| Custom 1,024 entries | 13.918 → 1.146 ms | −92.02% | 28.068 → 15.188 ms | −46.14% |
| Custom 4,096 entries | 61.630 → 4.975 ms | −91.97% | 123.864 → 66.565 ms | −46.78% |
| Escaped 1,024 entries | 23.168 → 5.858 ms | −73.96% | 36.199 → 24.082 ms | −34.46% |
| 1,024 entries, 768 per-entry problems | 8.876 → 1.027 ms | −88.43% | 15.143 → 8.774 ms | −41.98% |

All listed indexed target cases win 9/9 paired CPU, every target shown has all nine valid CPU triples. Wall follows. Counting requested live-byte high water in the admission-only phase on Modules: **94,965 → 21,013 B**; Extensions **53,833 → 12,568 B**; custom 4096 **8,813,035 → 2,679,421 B** (−69.6%). In that last admission case allocation/reallocation events **94,253 → 73,738**, requested allocation bytes **15,656,852 → 10,009,535**; after result drop both return to baseline. **Combined admission + final read peak is unchanged** at 8,813,035 B because the canonical read remains mandatory. Combined requested allocation bytes **31,354,678 → 25,707,361**, not process RSS/PSS.

## Ordinary and compatibility

All 29 exact local parity cases (58 System/Counting parity invocations) pass. Actual final snapshots contain expected rows, diagnostics and duplicate filtering, and fatal errors match full canonical behavior. The complete measurement suite contains 44 timing cases (1,188 measurements), 58 Counting comparisons (116 invocations), 29 preparations, and 58 parity invocations: **1,391/1,391 actual success**, independently reconstructed from exact raw records, with clean own groups. Missing/null/duplicate/unknown header, malformed numeric/JSON/UTF-8/depth, invalid format/category, index directory and legacy limits were checked; some are memory/parity-only by the predeclared timing plan. All fatal and legacy requested allocation metrics are equal.

- Empty ordinary: admission paired −0.45% CPU, AA spread 9.1%; both −1.93%, AA 3.9%. Ordinary indexed one/four/32 all substantially improve.
- Valid legacy fallback: admission absolute CPU medians 20.896 → 25.936 µs, paired **+11.09% CPU/+11.12% wall**, but same-arm AA median spread **32.3%**, 3/9 paired wins and only 2/9 B above both same-triple A values. A ranges 13.585–31.076 µs, B 14.701–30.444 µs; this control is noisy, not a confirmed ordinary regression. Admission + final read paired **+1.95% CPU/+1.94% wall**, AA 3.1%, 4/9 wins. Allocation counters identical (admission peak 70,101 B, 78 events, 75,861 B requested), and source/optimized call retains same full skill discovery. Keep both measured values rather than claiming faster legacy.
- Other possible adverse medians within AA: bad-format admission +4.53% vs AA 11.1%; deep both +1.87% vs AA 13%; missing entries admission +0.99% vs AA 3.5%. No material confirmed ordinary/fatal loss. Short CPU validity limitations remain explicit in the raw summaries (all wall retained). Legacy-bad admission −2.45%, legacy-empty admission −1.54%, no universal fallback performance claim.

This validates isolated local schema/admission/read cost, plus the separate actual native semantic gate below. No measured timing of Git/network/checkout, entire refresh, Desktop UI, startup, device, PSS/RSS, or user prevalence.

## Actual hosted native gate (not performance timing)

- [V3 exact native run 53067819364](https://github.com/Qweasd123tg/proteus-modules-dot/actions/runs/53067819364/job/164327996217), job **164327996217**, conclusion **success**, workflow commit `e92b52c2c8de4acd72fa95ba2b8d27e0863d2e30`, exact one-shot workflow SHA-256 `15a48c391ea4dac20979dbc2e462b7587edc8afebda96f7cca79cf2f6911618a`.
- Actual fresh Rust/Cargo 1.100.1 locked `proteus-native` no-default-features test link: 31m 10s, 269,989,040 B ELF SHA-256 `40a3d59f7b69b94a3a04909fa730509ba2e256163315acb0cccba92a723e1818`; Cargo reports `fresh:false` for the newly compiled test executable; the guard rejects a cached `fresh:true` artifact. Actual locked contract checkout `d897559b8649eb3a775c55ee1622443a9131371e`, unchanged. Linkage `ldd` exit 0 and registry `--list` exit 0, **1,919 unique registered tests** (only the declared 48 selected).
- Actual individually exact test outcomes: candidate indexed/legacy staged publish validation **3/3**, skill document **2/2**, Git tree records **2/2**, Git source/export **9/9**, local catalog/integration/MCP/plugin identity **27/27**, prebuilt **5/5**. **48/48 passed, 0 failed, 0 ignored** among selected. No unrelated build or network test executed. All 48 native raw stdout byte strings independently reconstructed from emitted group logs; every original per-test byte count and SHA-256 matched (10,537 total stdout bytes, 0 stderr). All 51 guarded commands (build, linkage, registry, 48 exact tests) exit 0, no surviving children/cleanup errors. Fresh ELF hash rechecked, strict reverse and clean original source restored, actual final receipt 2027-01-01 01:47:43 UTC.
- Prior [V2 run 53063741729](https://github.com/Qweasd123tg/proteus-modules-dot/actions/runs/53063741729/job/164314674429) failed in the **test selection guard before any test ran**, despite successful fresh native compile (29m 38s), linkage and registry. Its substring selected 50 local-name matches, of which 23 were unrelated other module names; the intended root contained exactly 27. Both runs had the identical exact registration list SHA-256 `27836ca568a868ce6cb090d712de7ce88fc06d79c3459878e9c649368b3b2bc7`. V3 fixed only the workflow selector (rooted registry + every declared complete name `--exact`); product patch, Rust/pins, test names and scope unchanged. No native pass/count from V2.

Native reproduction from the actual clean base after applying this single patch:

```sh
python3 -B scripts/test.py -p proteus-native --bin proteus-native \
  --no-default-features --locked --jobs 1 --no-run \
  --message-format=json-render-diagnostics
```

Use the fresh Cargo compiler-artifact whose target is the `proteus-native` binary and `profile.test == true` with `fresh == false`; check actual linker dependencies, complete `--list`, then run the exact 48 declared test names individually with `--exact --test-threads=1`, under private HOME/XDG/TMP, local-file-only synthetic Git fixture environment. The actual public workflow contains exact build/source/registry/guard commands. Reverse the exact product patch and confirm clean base. The native binary is an unoptimized test artifact; all reported performance numbers above are the separate optimized local phase.

## Evidence hashes (SHA-256)

- Source fixture main: `b829c5a6fc74c057d656ad6380dd759fe0f8e9ed1bd3042f5cc47841ad053d5b`
- Plan: `8fab6216461b0c4bb77792b19dc39d8f9270a22eb1be55aef00dbd875eb64dfc`
- V1.1 actual resolver prediction HOLD: `8bb5392bd9ed14e7662831d7f9dbcbf7a63d7acebe427d28ae2276b30d96cec1` (only memchr expected default was absent). V1.2 actual source/vendor receipt `2b172bf869edc01a777ccb4897cf235a7eb351938823c6c7b1e93b9b49b10f21`; authenticated resolver `9e9b6d4212effb3e16fce3529977bc11cc5380344c5d36b514d463fa3eccde1d`; same exact generated lock `d8ace0cb87df621364c8315ffbe3c78b3abc047633eb6b37b7d3e0c1f4bd95b4`.
- Build receipt `f6776fdbce3f387dbb9d1187ad0ca68259feab9371589edf4f15f64cff324b07`
- System ELF `f264fdfda2c89c20017210813b6968d06714e6700781e8533a738abe94545834`; Counting ELF `7de350c9eb940346b68d7ab2313bbfc5055a519058675cc69699435f3f002a1c`
- Complete receipt, 2,218 B: `99ceed2ba01d135133839883b1c946e5609655d8e3292196f60f606c0a410d42`
- Raw JSONL, 1,800,960 B: `2eb4d0e687a51039a6d9871ec3985af3890a3fd7a6d26603800efa598f7a4a4e`
- Timing summary, 76,413 B: `ffd79d5ddeff848eb91bb3aa5d123c4502047c7eef6f963e2803a8df5502e098`
- Memory summary, 24,288 B: `f43517815c14a9810aaa7f426d9f907f62ce1f53b998b0f63767f8c079dd6236`
- Run plan, 36,974 B: `caaa22e1cd4fb42454027b4d5efc2c81e5d5d56a7ae9a80059b1545f3a7a72e1`

- V3 decoded public native job log, 243,078 B: `7cf13d016f8ab009a4f394fd5cf2c77ff18b57773f1bd955bd6d23adc4bd1c65`
- V3 native exact 48 test receipt JSONL, 42,619 B: `cc63e078b34563f79af9b0d664737c144d47f467bee57f6f2faa84d817590e08`
- V3 native success manifest, 5,795 B: `736445035efae32cc2dcfdab03712e83df3ef508ff00f61ea019c694e50eb5fd`
- V2 decoded public job log, 297,448 B: `2350b8efd8c99204d99ca70862feb14d2afb42a105be46d4d71fce87fa324ce2`; compact selected actual failure log excerpt (only ephemeral runner path normalized), 11,598 B: `fcd371f9ffc52ec7bda167254ad1daea73969f5d7fe6257bc57d2dc52f241529`; failure manifest, 2,033 B: `439f3a23dc8843941b83993736f12fb7e6756243e7ef47946f3d28f11d96b5e6`
- All-118 accepted series prerequisite audit, 25,309 B: `b120d53a7837415b51673977f6b48d9c5d24d64b3662c812508ab1e8120c3e62`

**Scope:** accepted local architecture cut with exact native semantic gate. No new retained cache, pin/Forge/app main change, no weakening final admission or authority, no device/FPS/whole-app RAM or general user-frequency claim. Full native release/Desktop/Git-network and long-session device validation are separate. Numbered publication is by DOT, not an upstream app branch change.

