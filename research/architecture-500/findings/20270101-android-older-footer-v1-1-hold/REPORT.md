# Android older archived footer interval V1: rejected host experiment

**Decision: HOLD / no product patch.** Repeated queries of one old, very long archived footer become nearly constant time, but ordinary queries and alternating old footers become materially slower. This is not an accepted Architecture-500 patch. No APK, device, whole application, native test, allocator, PSS or RSS result was measured.

## Baseline, hypothesis and scope

- Repository: `Proteus-harness/Proteus-android`, main `2bee191c3fa581e07a4e601913272ae873f3b685`. The preceding source base `d62868be99f7be5d395549c96ee7f9185aade350` has identical relevant Rust source, lock and toolchain; the newer commit changes documentation only.
- Product candidate: `gpui-lab/src/session.rs` only, 8 exact patch hunks, blob `86eedea1d955275eeb104ccd1d9633d1fdc97d48` → `3efcf55c297642fad15ab2438420a721bbdc4136`. Candidate SHA-256 `2ed8e32cd8528b947c09781988875eee1fd155e8babb1c8a49294a3d87bb1e0d`, stable patch ID `40fa0e0eb36f10e7d1b14f65f6e1cfaed6f7dc41`; exact forward/reverse source review passed.
- Existing `Thread::has_answer` uses latest archive markers, nearby edge and live-tail paths. An older footer before that known marker falls back to a reverse range scan for the nearest User or nonblank Assistant. `transcript.rs` renders copy affordances by invoking this logic on visible footer rows. The Desktop phone projection and stamp producers can emit tool-only and terminal System footer rows; Android pages 100 rows/96 KiB, and foreground manual paging can retain contiguous history beyond the automatic prefetch window. A long older turn is legal, but frequency and actual redraw cost on devices are unknown.
- V1 stores one inclusive previously proved long interval (minimum 512 preceding rows), scoped to immutable archived rows. It leaves the existing latest/nearby/live and compact-group checks in source. Actual nonempty prepend, archive rewind, reset and release invalidate it; live slide and empty prepend preserve it. On a miss it uses the existing two-physical-slice archive scanner to establish the left edge. Alternating disjoint intervals can miss on every query. The extracted Thread wrapper grows 136 → 160 bytes, actual wire Message is 472 bytes; these sizes are not full-product Thread size or process memory.

## Exact host phase and parity

V1.1 changes only evidence guards, not the product or fixture algorithm. The first guard rejected Cargo metadata's target-union feature set before compilation; the fresh genuine offline lock, effective Linux feature tree and actual artifact features were then validated separately. Rust/Cargo 1.100.1, Linux x86_64, System allocator, release `opt-level=s`, panic abort, 16 CGUs; 8 exact pinned crates, 26 authentic source archives (including resolver-only target closure). Actual serial offline release link: 21.279 s, exit 0. Fresh dependency artifact data and final Cargo-recorded rustc invocation were independently checked. The measurement executable is the one 4,598,776-byte ELF identified below. Direct compiler-output review confirmed non-eliminated loop, original reverse-range/try_rfold on the old older-footer path, and new cache bounds/scan miss/512-distance admission. The fixture uses exact extracted predicate and Row projection bodies with actual wire::Message; projection and synthetic setup are untimed, and wrapper mutations are checked against relevant actual marker/invalidation bodies. It does not execute the complete production Thread or UI.

CPU 5, 17 cases × 9 balanced triples × 3 runs = 459 records, 19 parity lines, 25.133 s. Every trial has the same number of old/new queries; orders A0-B-A1, B-A1-A0, A1-A0-B each used three times. Per-result checksum, probe identity and boolean oracle matched, including compact on/off, true/false, whitespace-only Assistant, both deque slices, latest marker, 511/512, first miss, and modeled prepend/empty-prepend/slide/rewind/release/reset. Interleaved probes also matched exactly. Neither candidate native host test was executed.

## Measurements

Times are ns per footer probe; medians of the old pair mean and B are reported separately. Delta is the median **paired** percentage B vs mean(A0,A1), not the ratio of these two separately computed medians. A/A is median absolute difference of A0/A1 divided by their mean. W is B strictly worse than both A values across all nine triples. The 51 zero CPU-accounting samples are entirely in warm/new cases: their CPU ratios are invalid; report wall only, although 2 and 1 positive CPU triples respectively exist at span512 and absent. This is a schedstat accounting granularity issue, not zero work.

| Case | CPU A→B (ns) | Paired CPU delta / A/A / W | Wall A→B (ns) | Paired wall delta / A/A / W |
|---|---:|---:|---:|---:|
| live-one | 15.03→14.86 | +1.19% / 5.55% / 3 | 15.24→15.11 | +0.32% / 5.22% / 3 |
| live-ten | 19.60→21.32 | +8.78% / 9.69% / 5 | 19.46→20.55 | +9.27% / 6.22% / 6 |
| live100 | 90.97→117.50 | +28.08% / 3.18% / 9 | 92.78→117.58 | +29.05% / 4.53% / 9 |
| archive-small-old | 64.57→79.80 | +22.44% / 8.30% / 9 | 66.63→79.11 | +15.90% / 7.60% / 8 |
| archive-latest | 6.37→6.39 | +0.14% / 0.37% / 4 | 6.03→6.48 | +7.42% / 4.90% / 6 |
| archive-near-high | 14.62→21.31 | +45.83% / 17.74% / 9 | 13.69→20.27 | +48.75% / 8.28% / 9 |
| span511 | 387.01→404.39 | +5.65% / 2.64% / 6 | 392.20→425.76 | +8.23% / 3.28% / 7 |
| span512 | invalid (7 B zeros) | — | 380.95→7.77 | −98.10% / 5.40% / 0 |
| group4096-off | invalid (9 B zeros) | — | 2997.42→6.93 | −99.77% / 3.95% / 0 |
| group4096-on | 20.78→21.17 | −2.93% / 0.60% / 4 | 20.31→20.00 | +0.28% / 4.50% / 3 |
| system4096-on | invalid (9 B zeros) | — | 3258.81→6.73 | −99.78% / 5.37% / 0 |
| system10000-ring | invalid (9 B zeros) | — | 7973.84→6.76 | −99.91% / 4.13% / 0 |
| wide-absent | invalid (8 B zeros) | — | 2971.70→6.81 | −99.77% / 4.18% / 0 |
| wide-blank | invalid (9 B zeros) | — | 11099.89→7.06 | −99.94% / 6.22% / 0 |
| wide-first-miss | 6759.03→8851.86 | +39.43% / 16.53% / 7 | 6657.00→9989.19 | +49.63% / 18.11% / 8 |
| interleave2 | 3094.01→4997.96 | +59.99% / 0.16% / 9 | 3082.01→4981.16 | +62.31% / 4.36% / 9 |
| interleave3 | 1598.02→2530.27 | +55.86% / 8.74% / 9 | 1583.64→2455.34 | +53.51% / 7.84% / 9 |

All six warm admitted cases beat both old wall samples in nine of nine triples. The compact pure group already has the existing fast path; no gain claimed there. The first-miss control deliberately resets the candidate field each probe; that reset is fixture only. The candidate compiled loop includes a reset-mode branch even on warm cases, unlike the old loop; this and layout differences may contribute to small ordinary-control timings, but cannot establish a cause. The first miss and alternating cases exercise the changed two-slice miss algorithm; the regression is real for these exact phase controls, not proof of an isolated causal factor or real UI slowdown.

**Reject:** ordinary live100, small-old and nearby-high all lose materially on CPU nine of nine; alternation of two and three disjoint archive intervals also loses CPU nine of nine, and first-miss loses substantially. No additional timing or native checks are warranted for this V1. No numerical claim about Android FPS, PSS, RSS, battery, full chat scroll, session retention or actual footer prevalence. A future independently justified hypothesis, only if actual source profiling identifies this repeated work, is one exact-endpoint result witness for the stable archived prefix, retaining the old reverse-range scan literally on misses. It sacrifices interval reuse across adjacent endpoints and must preserve mutation/authority semantics and pass the same interleave, first-miss and ordinary controls. No further cache layer or source candidate is proposed.

## Evidence identities

| Item | SHA-256 |
|---|---|
| Product candidate | `2ed8e32cd8528b947c09781988875eee1fd155e8babb1c8a49294a3d87bb1e0d` |
| Baseline session.rs | `dd1aee989afabb083244f66189c2f6f86264dea2f870e0b18f4cbe894774c201` |
| Candidate session.rs | `dd4fb577414f376c733a80adf150b621509cc6c4aaccecdf52f7afe690ee7304` |
| fixture.rs | `0ad52b6ffd38eaaa3a40c1c9191cb55932358ae7cb57523bf7dd14b7a803e1e4` |
| old_phase.rs / new_phase.rs | `61705d0ba9d89136b4cb7a8d416d92aafe6797b06a4ac5daca069c2474fbe9f6` / `b20bc2a284b3100b254eb8d0d49e8fab062b77f2b674405ea0510e842030de7b` |
| wire.rs | `fc64543cbb12c240b833eaba185a31eab10e31dd32cb54e8f9ff9288b9649871` |
| Fixture Cargo.lock (fresh genuine offline lock, product lock untouched) | `e3a2547be34dd8cbcaa860194700d3ed747a384f7b6750326a895ae6116c1e86` |
| V1.1 guard / runner | `ddf9e8b676e2a2d6a6fc65ffb6593b1442deaa07bb53a30ead268f3b8c6fc904` / `05cb4d708156239dcfa37da2aaae0e53a268a1a5d00e61c60babd42ba7a18ccb` |
| Original incomplete pre-compile guard receipt | `a0d48a846d59054809b787d926a2038c874e9f9e8566aa597c3f2b66bc86e5c1` |
| Fresh complete build receipt | `aad485382b616f01b09e382a98fed3210f0ba1d6fe8f3b0d684dbb925f298f4b` |
| Executable | `ac98aa7e98fc4398ddb580b3482d01623e17c3f7a25d80c7aad626036518ee85` |
| Build log / disassembly | `18d0e715bc5d27bc7cec301583a00b91b0801b03cd7163b4abea74aced6a0103` / `cf1914d1102c1d78cf14321a3132fb088eeb7dcc4c5b57597152327d904ef38b` |
| raw.csv (26,114 bytes, original CRLF) | `3e829f8db91bd648570c890af644c92897babb39cecfce69ad783f5a985d3107` |
| parity.log (532 bytes) | `82c3b4bc1522fb5ee06243fe7e95fd762b0bd70029e46826d17b16f410b4b000` |
| manifest.json (2,685 bytes) | `832c1e9f2af91c4a50a957a6a8c226515e5f70845d4209cb6b44cb9b2bae4040` |

The original evidence files `raw.csv`, `parity.log` and `manifest.json` contain no internal paths and can be preserved byte-for-byte. The private machine-specific complete build receipt/logs remain retained as identities rather than public paths. No application branch, dependency pin, shared build workflow, protocol or authority change.
