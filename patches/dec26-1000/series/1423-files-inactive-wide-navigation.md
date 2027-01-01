# DOT #1423 — Files: do not republish an unchanged inactive wide file on navigation

Status: measured phase GO and actual narrow native A/B independent final review GO (333/335 tests). DRAFT pending the broader SDK workspace and Desktop synthetic chat exchange requested by AGENTS.md; not counted as accepted.

**Base:** Proteus-harness/Proteus-desktop-extensions `3c7dc2ac7e807c42d93db4c94d3239df0113e9bb` (tree `229ba2e8221ec6d3e3bd3cd3d9a1bf01ef761840`). Independent patch, no dependencies on preceding DOT patches. No manifest, protocol, dependency pin, Core, Desktop, or Forge changes.

| Path | Preimage Git blob | Patched Git blob |
|---|---|---|
| `sdk/src/host.rs` | `77a62e0447eab960377ae8a49ebf7816e717e38a` | `6d8e16655977753a84b9383e9c21f1d3cf0e63f7` |
| `sdk/src/host/views.rs` | `214f22a465f40cfc94ec0fae497a1a795604735f` | `8a22c37ed7430ffb16c9423d642417e59c1c5f44` |
| `packages/files/tests/refresh.rs` | `a1115b3cb6df889eac7b4dcb715413a47f2ffe5d` | `f8d9ec91dc6eb7f7c77e684d1feb54468dd06d13` |

Live Extensions `105848cb1b6cc275671f92dd2c02395e08a7fd0a` was one commit ahead when checked; exact three preimage blobs were independently fetched from GitHub at that commit and matched. Only quota describe/view changed in that comparison. Measurements remain attributed to the tested base, not a rebase or a live-build claim. Actual isolated clones passed strict `git apply --check --index`, staged forward application, source/blob identity checks and reverse applicability `git apply --reverse --check --index`. No working application branch modified.

## Cause and change

Navigation broadcasts otherwise unchanged mounted file roots. For a plain inactive wide document this serializes already-owned source bytes into another JSON/NDJSON widget and sends them over the extension pipe although the exact published root still belongs to that view. The new narrow early return checks a navigation-only callback, healthy successful write history, no visual-preference error, correct mounted context/session, a visible document route with explicit distinct active/own file paths, clean retained root, one source child with identical Arc, equal field/language/wrap, and the exact four-field Core text record (kind/path/size/text), 64–512 KiB inclusive. Direct requests, action replies and sequences, active or unknown selection, small/oversized files, Markdown, headers, diffs, changed sources, errors/loading, hidden routes and failures stay on the ordinary path. The transport failure latch remains sticky even after subsequent successful writes or unwinding. No unsafe code or data/protocol/limit changes.

## Measured release Files process + local synthetic protocol fixture

Separate fresh release A/B binaries using Rust/Cargo 1.100.1 and identical dependency closure. Both use synthetic loopback HTTP, actual local Files process and existing NDJSON exchange; CPU process clock pinned to CPU5, harness CPU4; no real model, Desktop/frame/GPU measurement. 12 cases ×9 balanced AAB/ABA/BAA triples ×3 fresh processes =324 observations. Each triple compares B with the midpoint of two A samples. Timed phase after startup/cache/HTTP setup; no timed HTTP revalidation. Reported old/new medians and median paired percentage are separate statistics.

| Scenario | CPU median A→B, ms | paired CPU | wall A→B, ms | paired wall | NDJSON bytes A→B | frames |
|---|---:|---:|---:|---:|---:|---:|
| One nav, 12×512 KiB tabs | 11.58→3.26 | −74.35% | 85.98→24.29 | −73.13% | 6,459,342→1,076,557 | 12→2 |
| 8 navs, 12×512 KiB | 95.01→14.92 | −85.30% | 723.42→103.78 | −85.37% | 51,674,736→8,612,456 | 96→16 |
| Escaped Unicode/quotes, 4 navs | 40.85→7.99 | −82.62% | 289.87→56.59 | −80.29% | 25,837,368→4,306,228 | 48→8 |
| Threshold 64 KiB, 16 navs | 25.82→3.68 | −87.04% | 154.71→22.72 | −84.42% | 12,951,072→2,158,512 | 192→32 |
| Two docs 64 KiB, 32 navs | 6.28→2.95 | −53.02% | 43.04→20.37 | −52.10% | 4,316,992→2,158,496 | 64→32 |

For the 8-nav 12-tab case, 40 MiB of unchanged raw source traversal/transmission removed (41,943,040 bytes); wire volume drops 43,062,280 bytes. Four target CPU scenarios win against both A samples 9/9; the two-doc scenario 8/9. All five wall scenarios 9/9. No extrapolation to full app or every navigation.

**Ordinary controls:** primary dense active, below threshold, small text, header, Markdown, panel+small, explicit wide all retained identical wire/frames. Predeclared adverse gate: paired median >5%, greater than median A/A spread, and B slower than both A samples in ≥7/9. No gate fired. The panel/small and explicit wide controls nevertheless received one independent confirmation run (54 further fresh processes, 18 triples total per repeated scenario when pooled; no exclusions/third repeat).

| Control | prior paired CPU / wall | repeat paired CPU / wall | pooled paired CPU / wall | pooled median paired absolute CPU / wall cost per wave |
|---|---:|---:|---:|---:|
| Panel + small | +18.14% / +44.86% | −5.06% / −7.44% | −1.02% / +3.88% | −0.229 µs / +12.013 µs |
| Explicit 512 KiB direct render | +16.77% / +1.26% | +7.63% / +7.63% | +8.23% / +4.44% | +99.345 µs / +286.091 µs |

Explicit control residual remains positive but below pooled CPU A/A spread19.00% and wall spread10.07%; B slower than both 8/18 and 9/18. Panel pooled spread21.44%/37.36%. Repeat/pooled original gate and conservative near-gate reproduction rule did not fire. Do not describe controls as proven zero-cost; these are the observed residuals. No confirmed memory saving: wide 8-nav after PssAnon median 8,618→8,660 KiB, VmHWM 10,874→10,932; escape case +452/+450 KiB respectively. Release ELF 1,845,656→1,854,024 bytes (+8,368 B).

**Equivalence:** all 324+54 processes exited cleanly, no timed HTTP and zero stderr. A/A and unchanged A/B control full hashes, starting views, fences and exact wire counts match. Target omitted raw byte counts are exact; all preserved route frames with unchanged counts match ordered hashes. The isolated fixture proves Files publication semantics and byte work, not actual Desktop consumption, end-to-end scroll latency, GPU or memory.

## Actual narrow native A/B

Full narrow SDK lib + Files binary and five integration targets: A 333 passed (195 SDK, 126 Files bin, 12 integrations), B 335 passed (196 SDK, 126 Files bin, 13 integrations), zero failed/ignored/filtered in both. Two added tests verify retained inactive file source across navigation and action/failure/identity invalidation; exact existing full names unchanged. Actual cargo graph 42 fresh events each, 27 exact locked registry checksums, separately compiled A/B. Both normal Files binaries and seven test harnesses admitted through actual Cargo executable paths/ELF hashes. A reused the identical successful compiled artifacts after two fixture-only guard corrections (Cargo's actual output layout and direct protocol view frames interleaved in libtest stdout); its 321 already successful tests were preserved, not rerun, and the remaining 12 executed once. B fresh build. No product retuning, tests removed, caches substituted, or synthetic native test result. Full Extensions workspace and actual Desktop synthetic/device exchange were not run; shared SDK AGENTS.md calls for broader verification. Current result is only the explicit narrow native gate and real Files process fixture.

## Evidence (immutable SHA-256; suggested public names, not current Git paths)

Only the independent patch and concise report are required. Exact phase summary/complete JSONs can be included as small evidence files; they contain synthetic fixtures only and no user data. Keep detailed native receipts/logs as private provenance since they include absolute build paths; publish the hashes and pass counts, not those machine paths. No ZIP.

| Suggested name / retained evidence | bytes | SHA-256 |
|---|---:|---|
| `1423-files-inactive-wide-navigation.patch` | 38,451 | `7c489749a6b3341a54ca090107cfae7b577bd3aad1187909e228992dbb826294` |
| `1423-phase-primary-summary.json` | 9,137 | `abbffa606c1c44ced46a294ca809f8bfc32a2a854569ba889c01bbb0952df21e` |
| `1423-phase-primary-complete.json` | 1,340 | `966fba089f867fe0be1e06690977ab7cd8b1017be574c251170b5d3f3a8bb5b3` |
| Primary raw (retained) | 991,768 | `b256c21b2d2f3a9c9ad6f939625f2334006ff1a99d126d108c37d2aee60bdbd7` |
| `1423-phase-repeat-summary.json` | 6,436 | `5fb7b5070412aecd8d6c605cdaa2b46b40ce6a4fd4adba028d7f8283fbf8b800` |
| `1423-phase-repeat-complete.json` | 2,208 | `4b6a21a0ecc16ed28fd42aeb8d1b95d1400e842a9f42e46de95c6cccd5903386` |
| Repeat raw (retained) | 90,223 | `dd32db8ecfe8ff751ca8a2e878ea8ec29a5d989acaf13cc552421018766d1c62` |
| Native A completion (retained) | 7,842 | `c11024bf5c6e20aaa02fd7607d3e3cafb01854b9b665200f4ddd2e4c5e31b228` |
| Native B completion (retained) | 8,382 | `f960e25f0896c7e24de49dfcbce6968c4c9b3ee5c85756ddfd396aa35e73449e` |
| Native A artifact graph | 49,861 | `50c11e385c88c27a18f52f55904db6b5176e9db75111683c257283c14e08a2ef` |
| Native B artifact graph | 49,861 | `0ecd6a73aca5dfcf2ddc221534981e48ab1b549a63f5457f7f516e3302baf2ee` |
| Release A ELF | 1,845,656 | `f0ae4b4b9448f707751241d159a49aac600f287651449865d12188709e4d97bb` |
| Release B ELF | 1,854,024 | `da8c0d34690de279907bf926a6163deb388976c35c531a41a7cafeff1a8440c8` |

**Remaining risk:** sparse eligible wide File navigation prevalence in real use is not measured. Direct wide-render CPU residual and process memory differences must not be hidden. Shared SDK wider workspace/device verification remains separate. No claim of global FPS or app RAM reduction.
