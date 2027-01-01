# Extensions: skip JSON decode only after a deferred GET is irreversibly retired — HOLD

**Decision: negative ordinary-control result; archive this exact variant, not an accepted architecture patch.** The target removal is real, and the actual body/loopback evidence is substantially stronger than a fabricated memory stand. However, very small live and late-retirement paths incur stable extra work. No native product B, no application branch modification, no new count.

## Source and scope

Exact Proteus-desktop-extensions baseline `3c7dc2ac7e807c42d93db4c94d3239df0113e9bb`, tree `229ba2e8221ec6d3e3bd3cd3d9a1bf01ef761840`. Product patch 18,756 B SHA256 `186d0fe2eb76175696541aa34cd0196b62e7d1087bc53de75238c55168966b9d`, patch-id `cffec5f24d8a0a28a9e7e80dc631b9a5385d947c`, two SDK-local files:

- `sdk/src/host/api.rs`: Git blob `b4af9ca923624f259f0b482754f2a6e8c09f29d0` → `a030f4262dacb3009a3a65c8c6034493748a9b9e`.
- `sdk/src/host/background_http.rs`: `f26166d7f6cefc6067b831a05ff9c8b3fe5ccb3e` → `67014d37ccf8bf9aeb32a9abbdee590f20a353a7`.

The old path reads the complete HTTP body, decodes owned JSON, and only then checks the irreversible discard flag before cache accounting. V1 separates the identical raw String read from the same parser and checks that flag before JSON decode; the second existing check before accounting remains. Nondeferred reads, POST, status/error precedence, UTF8/lossy policy, body size limit, raw drain, waiter/sibling ownership and slot cancellation unchanged. No public API, Core, IPC, contract or pin change. A late close after the new first check may still parse; the old second gate suppresses accounting when appropriate. The actual last-subscriber retirement is the only target, not every GET.

Producer proof: Desktop-pinned Core `d897559b8649eb3a775c55ee1622443a9131371e`, `crates/proteus-core/src/app_server/http/workspace.rs` blob `72e061adb0ccce42e2ff59f2635b008f49b6d33b`, legal regular UTF8 file <=512 KiB. Files document reads, Git history/cache and other SDK deferred GETs use existing read ownership. The actual SDK admits up to four in-flight HTTP operations, 10 MiB body read limit,32 read records,16 MiB cache. No real-user retirement prevalence measured.

## Executed provenance

One source-linked fixture image per allocator; both old and new paths compiled into each image, same locked graph. Source extraction proves exact old/new worker closure, pinned ureq Body reader and serde_json/accounting slices; no fake bypass. System times; Counting requested allocation/live/peak only. Rust 1.100.1 x86_64-linux-gnu, Cargo 1.100.1, opt=3 root, same pinned serde_json 1.0.152 preserve_order, ureq 3.4.2, rustix 1.1.5; actual selected 27 library/proc-macro artifacts (53 files),29 Linux registry archives (Windows resolver-only not fetched), identical metadata/effective tree for both links. System fresh build36.960 s, Counting5.858 s; both one existing extracted atomic fetch_update deprecation warning, no errors; exact process cleanup verified.

| Artifact | Bytes | SHA256 |
|---|---:|---|
| System ELF | 1,538,736 | `daa697ce28dbbf6f3340a3106aaacc9b6e31fffaef48fe4aa6ad568448c9cdf4` |
| Counting ELF | 1,538,320 | `e030315bcef23d612823afea6f7a5041b05f7b72dd2188e0c7377c8ac31ca315` |
| System link receipt | 6,337 | `aaa2eeda09e4959425db3826421c7a33de176440266b803dcb9acdffeccd67dd` |
| Counting link receipt | 6,343 | `5460a4fed664f52caa053d60ce2d8780727800d54e19300f267b0ed50dc833b8` |
| Dependency receipt | 31,724 | `abb2e5cb8cc26b230f63b3171984cd475099e55d493e34fb4ad46af03554fad4` |
| Source manifest | 9,217 | `79268638591f34359ecc3027e36327d3553c689396433055da8d2623582a58e6` |

Actual `nm/objdump`: System new at `0x6eb00`, Body adapter read at `0x6eb1c`, discard byte load/test `0x6eb36–3c`, shared serde_json parser call `0x6eb9c`, second owner check `0x6ec3e`, accounting `0x6ec82`. Old `0x6f400` decodes `0x6f4c0` before owner load `0x6f557` and accounting `0x6f5a2`. Counting corresponding new `0x63cc0` first owner `0x63cf6–cfc`, parse `0x63d64`, second `0x63dc9`, account `0x63e13`; old `0x645b0` parser `0x6466f`, then owner `0x646d4`, account `0x64727`. Live/early-retire share a runtime owner flag symbol per variant (not folded into separate hard-coded retirement functions). Old Input::read partially inlined versus new direct call; do not claim ordinary cost attributable solely to the extra atomic load.

## Actual phase results

Complete 1,498 raw invocations, 368.058 s suite: two real loopback invocations (one per allocator),200 parity rows (100 scenario groups per allocator, including eight groups of 256 seeded checks),108 requested-allocation rows (54 exact A/B controls),1,188 System CPU rows (44 cases × nine AAB/ABA/BAA triples). All raw stdout/stderr SHA checks, expected order/roster, process exits/cleanup, source/ELF and all79 frozen files verified independently; all44 summary objects reconstructed exactly from raw data. Minimum workspace14,874,910,720 B, tmp5,225,631,744 B, MemAvailable9,346,844 KiB. No incomplete spool or failed row.

Real loopback: legal 512 KiB file body encoded JSON **638,319 B**, same raw body drain; live, sibling-still-live and unscoped each old/new decode/account/delivery 1/1. Last-subscriber close and explicit invalidation old/new decode **1→0**, account/delivery **0→0**. No changed visible source or charge. Parity includes malformed JSON, duplicates, trailing, deep/bad number, body lossy/strict UTF8, limit/equal-limit, and retirement after decode/charge. Already abandoned internal error may differ, but no receiver/cache ownership or visible value exists. Both allocator outputs agree on parity; all memory cases return after-drop delta zero. This is actual source-linked HTTP/worker conformance, not full native application integration.

On the main canceled legal large-body lane (retirement before decode, actual pinned Body read included), escaped file CPU **1,773.09→153.46 µs**, paired **−91.25%**, 9/9 wins, all aggregate CPU samples≥44.33 ms; requested-live peak **1,656,148→1,048,576 B**, requests **45→17**. 1000-entry listing Body CPU **634.88→46.18 µs**, paired **−92.83%**, 9/9 wins (short B sample), peak **680,079→262,144 B**, requests **8,030→15**. Preowned-String lanes remove parser work after the completed body, e.g. escaped 512 KiB **1,459.47→0.255 µs (−99.98%)** and plain **153.63→16.49 µs (−89.38%)**; short B samples and raw input already prepared outside timing constrain these speed ratios. Raw HTTP read is not eliminated. These are phase CPU/memory and synthetic loopback semantics, not end-to-end HTTP latency, application FPS, IPC, PSS/RSS or process-uptime claims.

### Ordinary-control gate: fail

- 2 B live text: 76.74→93.19 ns CPU, paired **+20.48%**, wall **+20.47%**, A/A spread8.94/9.37%, B above both A in7/9, no paired wins. The aggregate is under20 ms at least once; do not call it a precise absolute product regression.
- Late retirement after decode, 2 B: 119.35→134.41 ns CPU, paired **+11.35%**, wall **+11.29%**, A/A7.09/7.10%, B above both8/9, only1/9 wins **with all aggregate CPU samples≥22.11 ms**. This avoids the short-sample caveat and fails the ordinary/race path gate.
- Retirement after accounting, 2 B: 76.92→90.70 ns, paired **+16.12%** CPU/**+16.05%** wall, A/A5.15/4.38%, B above both8/9 (short samples).
- 4 B live scalar:62.04→73.24 ns, paired **+18.42%** CPU/**+18.45%** wall, A/A4.12/4.08%, B above both8/9 (short samples).
- Tiny actual Body path is inconclusive (A/A66% live,29% retired, short samples); most ordinary wide/no-retire paths are within A/A spread. This does not waive the stable late-retirement control.

A size branch would still add an ordinary length test and the actual current compiled request adapter changed its inlining shape. Source cannot prove the previous small-path code survives; no threshold-retune or new variant is justified without a real architectural proof. Do not accept this variant by ignoring small absolute times or normalizing against unmeasured network latency. The candidate is parked; no native B or patch count.

### Complete CPU controls

Retirement codes: 0 live,1 already retired after successful raw read,2 during decode,3 during accounting. Text = prepared owned String, Body = actual pinned ureq Body read from prepared input. Absolute numbers are median aggregate/repetitions, paired deltas are median B / average of the same triple's two A values. A/A shown as median max/min−1 (CPU / wall), “above” number of triples B exceeds both A (CPU / wall). “Low” any aggregate CPU sample <20 ms. Figures intentionally use ns/op for all rows; no cross-device interpretation.

| Source / size argument / transport / retirement | Reps | CPU ns/op A→B | Paired CPU | Paired wall | A/A CPU/wall | B above both | Low |
|---|---:|---:|---:|---:|---:|---:|:---:|
| tiny / 0 / text / 0 | 200,000 | 76.74 → 93.19 | +20.48% | +20.47% | 8.94 / 9.37% | 7 / 7 | yes |
| tiny / 0 / text / 1 | 200,000 | 124.49 → 90.06 | -24.72% | -24.83% | 7.18 / 7.13% | 0 / 0 | yes |
| tiny / 0 / text / 2 | 200,000 | 119.35 → 134.41 | +11.35% | +11.29% | 7.09 / 7.10% | 8 / 8 | no |
| tiny / 0 / text / 3 | 200,000 | 76.92 → 90.70 | +16.12% | +16.05% | 5.15 / 4.38% | 8 / 8 | yes |
| scalar / 0 / text / 0 | 200,000 | 62.04 → 73.24 | +18.42% | +18.45% | 4.12 / 4.08% | 8 / 8 | yes |
| file-plain / 128 / text / 0 | 100,000 | 1,227.74 → 1,254.37 | +1.15% | +1.14% | 5.16 / 5.18% | 3 / 3 | no |
| file-plain / 128 / text / 1 | 100,000 | 628.12 → 68.20 | -89.06% | -89.02% | 3.99 / 4.01% | 0 / 0 | yes |
| listing / 16 / text / 0 | 5,000 | 11,798.04 → 12,062.75 | +1.16% | +1.16% | 3.97 / 3.99% | 3 / 3 | no |
| listing / 16 / text / 1 | 5,000 | 7,412.66 → 160.01 | -97.91% | -97.90% | 5.34 / 5.33% | 0 / 0 | yes |
| file-plain / 65536 / text / 0 | 1,500 | 60,670.35 → 60,653.34 | +1.09% | +1.11% | 4.81 / 4.84% | 5 / 5 | no |
| file-plain / 65536 / text / 1 | 1,500 | 16,376.75 → 2,235.54 | -86.78% | -86.65% | 5.41 / 5.40% | 0 / 0 | yes |
| file-escaped / 65536 / text / 0 | 1,200 | 191,553.49 → 188,232.27 | -1.22% | -1.25% | 3.08 / 4.50% | 1 / 1 | no |
| file-escaped / 65536 / text / 1 | 1,200 | 176,142.20 → 2,722.69 | -98.48% | -98.46% | 1.72 / 1.66% | 0 / 0 | yes |
| file-plain / 524288 / text / 0 | 400 | 474,308.96 → 470,706.61 | +0.49% | +0.44% | 2.99 / 3.03% | 4 / 3 | no |
| file-plain / 524288 / text / 1 | 800 | 153,630.36 → 16,487.27 | -89.38% | -89.26% | 2.42 / 3.98% | 0 / 0 | yes |
| file-plain / 524288 / text / 2 | 400 | 153,833.87 → 154,540.96 | +0.46% | +0.44% | 2.76 / 2.45% | 3 / 3 | no |
| file-plain / 524288 / text / 3 | 400 | 467,351.02 → 472,838.13 | +2.34% | +2.82% | 2.23 / 2.22% | 6 / 6 | no |
| file-escaped / 524288 / text / 0 | 400 | 1,620,893.69 → 1,627,254.88 | -0.33% | -0.56% | 2.62 / 3.08% | 2 / 2 | no |
| file-escaped / 524288 / text / 1 | 800 | 1,459,471.66 → 254.61 | -99.98% | -99.97% | 1.75 / 1.95% | 0 / 0 | yes |
| file-escaped / 524288 / text / 2 | 400 | 1,449,288.95 → 1,455,546.33 | +0.89% | +1.41% | 1.80 / 2.48% | 5 / 5 | no |
| file-escaped / 524288 / text / 3 | 400 | 1,615,426.99 → 1,606,350.84 | -0.88% | -0.58% | 2.20 / 1.56% | 1 / 1 | no |
| file-unicode / 524288 / text / 0 | 400 | 628,233.88 → 623,206.06 | -0.39% | +0.30% | 1.48 / 1.47% | 3 / 4 | no |
| file-unicode / 524288 / text / 1 | 800 | 479,327.18 → 672.91 | -99.86% | -99.76% | 1.74 / 1.83% | 0 / 0 | yes |
| listing / 1000 / text / 0 | 200 | 921,338.25 → 925,343.44 | +2.34% | +2.35% | 3.45 / 4.51% | 6 / 6 | no |
| listing / 1000 / text / 1 | 300 | 572,780.01 → 7,518.45 | -98.75% | -98.72% | 1.64 / 1.78% | 0 / 0 | yes |
| listing / 1000 / text / 2 | 200 | 615,322.40 → 684,089.17 | +4.19% | +4.18% | 9.48 / 9.46% | 4 / 4 | no |
| listing / 1000 / text / 3 | 200 | 919,491.99 → 913,053.09 | -2.03% | -2.00% | 4.63 / 4.64% | 2 / 3 | no |
| tiny / 0 / body / 0 | 20,000 | 301.87 → 343.31 | +1.94% | +1.93% | 66.11 / 66.10% | 3 / 3 | yes |
| tiny / 0 / body / 1 | 20,000 | 328.59 → 357.73 | +3.64% | +3.61% | 29.21 / 29.21% | 3 / 3 | yes |
| file-escaped / 524288 / body / 0 | 200 | 1,935,470.17 → 1,915,210.15 | +1.46% | +2.20% | 4.15 / 4.16% | 4 / 4 | no |
| file-escaped / 524288 / body / 1 | 300 | 1,773,086.29 → 153,455.74 | -91.25% | -91.24% | 5.29 / 4.92% | 0 / 0 | no |
| listing / 1000 / body / 0 | 200 | 1,133,478.60 → 992,590.09 | -1.46% | -2.07% | 2.59 / 2.92% | 2 / 3 | no |
| listing / 1000 / body / 1 | 300 | 634,879.82 → 46,176.29 | -92.83% | -92.81% | 2.56 / 2.56% | 0 / 0 | yes |
| malformed-early / 0 / text / 0 | 100,000 | 154.68 → 168.58 | +8.82% | +8.77% | 8.49 / 8.49% | 7 / 6 | yes |
| malformed-early / 0 / text / 1 | 100,000 | 152.55 → 94.95 | -38.18% | -38.11% | 5.68 / 5.68% | 1 / 1 | yes |
| malformed-late / 524288 / text / 0 | 400 | 1,527,326.00 → 1,522,674.36 | -0.45% | -0.80% | 1.84 / 1.58% | 2 / 2 | no |
| malformed-late / 524288 / text / 1 | 800 | 1,529,831.56 → 279.20 | -99.98% | -99.97% | 1.57 / 1.50% | 0 / 0 | yes |
| malformed-late / 524288 / text / 2 | 400 | 1,521,038.99 → 1,512,428.12 | -1.43% | -1.54% | 3.25 / 2.58% | 1 / 1 | no |
| trailing / 65536 / text / 0 | 1,200 | 17,471.85 → 17,256.80 | -3.06% | -3.11% | 4.73 / 4.86% | 2 / 2 | no |
| trailing / 65536 / text / 1 | 1,200 | 17,732.60 → 2,204.78 | -87.40% | -87.27% | 3.31 / 3.30% | 0 / 0 | yes |
| random / 123 / text / 0 | 20,000 | 131.27 → 138.19 | +8.02% | +8.02% | 16.42 / 16.33% | 5 / 5 | yes |
| random / 123 / text / 1 | 20,000 | 133.11 → 95.51 | -25.59% | -25.49% | 10.01 / 9.99% | 0 / 0 | yes |
| duplicate / 0 / text / 0 | 80,000 | 560.75 → 561.89 | -1.36% | -1.57% | 5.82 / 5.83% | 3 / 3 | no |
| duplicate / 0 / text / 1 | 80,000 | 413.20 → 70.50 | -83.08% | -82.95% | 1.99 / 1.99% | 0 / 0 | yes |

### Selected requested allocation controls (absolute bytes)

Counting peak = extra requested-live above prepared input baseline; requested bytes = allocation/reallocation requests, not process RSS. Raw input remains owned beforehand; every case reaches after-drop zero. Complete 54-pair raw records retained.

| Case | Source bytes | Prepared requested-live | Extra peak A→B | Requests A→B | Requested bytes A→B |
|---|---:|---:|---:|---:|---:|
| tiny / 0 / text / 0 | 2 | 2 | 0 → 0 | 0 → 0 | 0 → 0 |
| tiny / 0 / text / 1 | 2 | 2 | 62 → 64 | 1 → 1 | 64 → 64 |
| scalar / 0 / text / 0 | 4 | 4 | 0 → 0 | 0 → 0 | 0 → 0 |
| file-plain / 128 / text / 1 | 181 | 181 | 971 → 64 | 12 → 1 | 1,399 → 64 |
| file-plain / 524288 / text / 1 | 524,344 | 524,344 | 525,131 → 64 | 12 → 1 | 525,559 → 64 |
| file-escaped / 524288 / text / 1 | 638,319 | 638,319 | 1,246,027 → 64 | 29 → 1 | 1,967,340 → 64 |
| file-unicode / 524288 / text / 1 | 548,175 | 548,175 | 1,213,259 → 64 | 28 → 1 | 1,901,794 → 64 |
| listing / 1000 / text / 1 | 258,296 | 258,296 | 676,367 → 64 | 8,016 → 1 | 749,871 → 64 |
| file-escaped / 524288 / body / 0 | 638,319 | 638,455 | 1,656,148 → 1,656,148 | 44 → 44 | 4,064,396 → 4,064,396 |
| file-escaped / 524288 / body / 1 | 638,319 | 638,455 | 1,656,148 → 1,048,576 | 45 → 17 | 4,064,460 → 2,097,184 |
| listing / 1000 / body / 0 | 258,296 | 258,432 | 680,079 → 680,079 | 8,029 → 8,029 | 1,274,063 → 1,274,063 |
| listing / 1000 / body / 1 | 258,296 | 258,432 | 680,079 → 262,144 | 8,030 → 15 | 1,274,127 → 524,320 |
| file-escaped / 524288 / text / 2 | 638,319 | 638,319 | 1,246,027 → 1,246,027 | 29 → 29 | 1,967,340 → 1,967,340 |
| malformed-late / 524288 / body / 1 | 638,318 | 638,454 | 1,656,189 → 1,048,576 | 47 → 17 | 4,064,540 → 2,097,184 |

## Exact raw evidence

The original raw file is 1,027,040 B, SHA256 `6ac61355a4bddec34b6970c3d8554a47ca1972542c7e76314f58969d8006c791` (1,498 JSONL records). Summary55,220 B `d2e2526a39d915db5c9d2a44bb0aa853f04b013fb727f8d374712b666c9ef019`; original plan44,705 B `cbc10db86cc0b3e052374359139feea8b773eb2ec3c71d5e7ef97c5ffff33eb8`; completion16,814 B `80899bddd2fcef0aef99fceda24a7c50fe5cbfbacad647643634c346a2053515`. A public path-normalized plan/receipt derivative has separately identified SHA and never replaces the originals. The raw/summary chunks are exact byte slices, reassemble in order. Source fixture, recipe, dependencies and candidate identities are separately preserved. No executable upload or application source modification in this report.

**Acceptance remains HOLD.** If a future structural design can preserve the actual ordinary request/decoder path and demonstrate the same removal with clean controls, it must be a new independently measured candidate followed by full Extensions workspace and actual Desktop synthetic protocol exchange. This exact completed phase is a negative architecture research result, not a count.
