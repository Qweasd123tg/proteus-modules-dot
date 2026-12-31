# Reuse exact HTTP response admission charge in Git worktree cache (read-only)

Base Extensions `3c7dc2ac7e807c42d93db4c94d3239df0113e9bb` (remote main verified earlier this cycle, AGENTS read, relevant source unchanged). SDK shared owner not in edit scope. No changes, no native build, no numbered patch. Distinct from State-frame producer dedup, A0072 defer inbox decode, or byte-limit weakening.

## Exact repeated stage
* `sdk/src/host/background_http.rs` f26166d7f6cefc6067b831a05ff9c8b3fe5ccb3e: `ReadTransfer::response_bytes` already counts full compact serde_JSON response, before admission to Reads::tick's 16MiB shared cache. When object has <=32 fields, first eligible string >=64KiB and at least eight escape bytes in first 1024 bytes, it computes exact standalone quoted string charge via existing SIMD-friendly `encoded_json_string::length`. It serializes the envelope with that field replaced by empty string, adds charge−2, then discards per-field charge; total is retained in ReadEntry::Cached.bytes for one-second TTL. `Reads::reuse/read_in_workspace` returns only Arc<Value>. `Host::deferred_take_commit_inspector` already uses exact cached-byte ownership gate for a particular transfer, but generic shared API doesn't expose charge. Synchronous stand-alone path has no prior SDK charge.
* `packages/git/src/cache.rs` 7fe048f91120978de2445ce769b44ddc17eb7b96: WorkingCache::read_patch gets exact scoped Arc reply from `deferred_shared_api_for_revision("/workspace/diff",... expected)`. Existing revision guard decides whether to admit. WorkingCache::insert calls Retention::replace and computes path charge + encoded_response_bytes; WorkingDiff::encoded_response_bytes iterates the same frozen object, escapes/counts the same patch again, stores patch_bytes if successful. `packages/git/src/changes.rs` df5ef5a6aa549fe30bffc0fcfb870cc67d4816c0: Page::fit_diff charges existing header and quoted patch bytes; existing patch size memo means no third full scan. The second exact scan is unnecessary if receiving SDK charge certificate of the exact same raw object, not reconstructed JSON.
* Full commit/diff `packages/git/src/history.rs` 41076659… also leads to HistoryCache::weight with exact original raw response and alias/path overhead. Total receipt can be reused only when raw object unchanged; nested inspector wrapper extraction and projection need separate proof. No claim for arbitrary processed fields or other packages; their own transformed wire budgets must remain exact.

## Source-only proof
Direct Rust1.100.1 -O, CPU3, pinned actual serde_json1.0.152/serde/anyhow existing SDK dependencies (deps.txt), exact extracted SDK response_bytes, Git encoded_patch_response_bytes, original support/encoded_{byte_budget,json_string}. Synthetic actual diff-shaped JSON object; original stage includes SDK charge then Git cache/page charge (not HTTP network/parse/cache locking). V1 broad receipt includes total and optional field ordinal/charge; V2 narrow only consumes selected SDK 'patch' field witness; absent/unrelated/ordinary fallback calls original Git charge. V2 records ordinal during existing selection, body otherwise identical. No field/source copies, no new encoded JSON bytes or wire format. Both checked 63 combinations ×7 limits ×2 consumers (single-file and page) =882 case comparisons each, including rich escaped UTF-8, controls, CRLF, ordinary plain, another selected field preceding patch, >32-field object, missing/non-string patch and exact/short budgets. Compact serde_json::to_vec verifies original SDK count. Boundary cases beyond cache budget are semantics tests only, not admitted real payloads.

Exact sample 262,152-byte rich patch: total encoded response 320,497B, quoted patch 320,410B. ~1MiB rich patch 1,048,590B →1,281,699B total, quoted 1,281,612B. These are exact charge witnesses, not actual allocated bytes or traffic. Both budget checks remain logically charged at full original values. One complete original patch scan removed on selected 'patch' path; no payload memory saving claimed. Carrying a couple scalar words per cache record may marginally increase memory; no retention beyond actual receipt owner.

7 randomized A/A+B triples, process user+sys CPU in µs/combined charging operation. V1 broad:
| fixture | A | B | pair A/B | pair A/A | wins |
|---|---:|---:|---:|---:|---:|
| rich 200B page | 1.590 | 1.796 | +6.69% | −2.99% | 3/7 |
| plain 200B page | 1.078 | 1.533 | +66.69% | +10.96% | 0/7 |
| rich 256KiB page | 171.51 | 87.955 | −49.09% | −0.78% | 7/7 |
| rich 1MiB page | 651.015 | 395.74 | −48.42% | +11.79% | 6/7 |
| CRLF 1MiB page | 814.835 | 416.745 | −50.65% | −4.73% | 7/7 |
| plain 1MiB page | 1264.32 | 1169.505 | +1.10% | −3.12% | 3/7 |
| plain 1MiB single | 1177.3 | 1000.44 | −31.79% | +8.65% | 6/7 |
| other 1MiB page | 6447.65 | 3806.725 | −39.06% | +8.67% | 6/7 |
| wide 256KiB page | 742.03 | 765.35 | −0.09% | +23.33% | 4/7 |

V2 selected patch only:
| fixture | A | B | pair A/B | pair A/A | wins |
|---|---:|---:|---:|---:|---:|
| rich 200B page | 1.790 | 1.920 | +7.26% | −0.16% | 3/7 |
| plain 200B page | 1.478 | 1.831 | +12.53% | +0.93% | 2/7 |
| rich 256KiB page | 280.9 | 113.651 | −41.29% | −7.35% | 7/7 |
| rich 1MiB page | 656.285 | 354.48 | −45.99% | +15.74% | 7/7 |
| CRLF 1MiB page | 1045.54 | 418.855 | −60.98% | +19.59% | 7/7 |
| plain 1MiB page | 1538.82 | 1511.315 | +2.58% | +6.02% | 3/7 |
| plain 1MiB single | 1354.195 | 1219.34 | −5.23% | −4.04% | 4/7 |
| other 1MiB page | 11712.425 | 7764.1 | −28.00% | −14.4% | 5/7 (noise, same charge route) |
| wide 256KiB page | 814.72 | 861.29 | +5.72% | +6.19% | 3/7 |

Small controls remain not GO for either unconditional implementation. Larger V2 direct-witness route removes a whole repeated pass and shows consistent large improvement, not proof of production end-to-end win. Original first charge runs HTTP worker; duplicate Git charge occurs on protocol thread. Network, JSON decode, wire publication, actual user wait and memory unaffected in this experiment.

## Required implementation invariants/next gate
Opaque SDK-produced immutable receipt carries exact Arc<Value> plus total charge, optional selected field ordinal and quoted charge, bound only to same cache generation/path/query/session/workspace/revision/inspector mode and successful admitted reply. No extra field-key string allocation (ordinal from existing selection, verify actual key on read); no detached/caller-supplied numeric claim, no hash or revision-only inference and no mutable owner where receipt survives content edits. If no exact field witness, wrong field, synchronous path, transformed map, or nonidentical Arc, leave existing charge route. For WorkingCache exact selected patch, check total <= available (8MiB minus path); charge total and set patch_bytes only on success as original. Keep all LRU replacement/eviction/aliases/count semantics, revision mismatch/invalid token/error and cache TTL/invalidation, permission/session scoping, Page per-file header/punctuation, escaped wire limits and oversize behavior. Never use total raw HTTP byte count (compact re-encoded count differs).

Offer receipt only on actual route requesting large eligible charge reuse; preserve original ordinary fast path (neither prototype met strict ordinary control goal), avoid new branch overhead across all other SDK consumers. Full native SDK and Git tests, exact LRU/applying budgets/alias sharing, cache invalidation and sibling owners, wrong field and synchronous fallback, oversized/error conditions, real page/one-file pending-response admission, user-device timings. Runtime owner must approve SDK/API changes. Read-only HOLD, do not count a patch.

Raw logs, source extracts, prototype variants and commands in this directory.

## Actual current producer limit and exact 4MiB page gate follow-up
Verified remote Core main 608f6239a780e3513274c7107cdde42fe3d991dd. Actual `crates/proteus-core/src/app_server/http/workspace.rs` f88e820b… defines MAX_BYTES=512*1024, `workspace/git/command.rs` 052a15a5… run caps stdout, `workspace/git/diff.rs` 75a24510… returns kind too_large without patch on truncated output, accepts valid UTF-8 nonbinary patch, and actual body contains path/kind/patch/revision. **The 1MiB+ raw patch synthetic rows above are NOT reachable from current ordinary working-diff route**; retain only as robustness/isolated scaling evidence, not real-product potential. The 256KiB and actual patch below are within limit.

Generated a real Git patch in isolated fixture with `git diff --no-index --no-color` over two 176,000-byte text files (Unicode-independent quotes, CRLF, escaping). Actual patch 368,243B, SHA256 d61da9fb3068a186896a4fa251a6bc90c7038155c297c0a7ed8cbf9fcb38c12d. Exact 4-field Core-shaped reply produced compact total 432,313B, SDK-selected field ordinal 2 ('patch'), quoted charge 432,250B. Real cap satisfied. Old/new exact 7-limit and both consumer parity passed. Source-extracted production FileHeader/diff_info and fit_header checked exact 32-byte framing reserve + escaped header total 91B, equality/one-byte-short, and 40-file maximum with 4MiB page budget. Both routes include 9 of the identical fixture patches, leave 303,235B, refuse tenth. This is exact page admission arithmetic, not complete Page UI lifecycle. Native fixture replays same real Git patch via exact SDK + Git count paths. V2 CPU actual:
* Page: 265.553→138.723 µs, paired −51.31%, 7/7, A/A +4.12%.
* Single-file: 247.122→122.698 µs, paired −47.93%, 7/7, A/A −2.47%.
* Existing selection enumerates bytes in only bounded 1024-byte probe, stores ordinal in same field iteration (no re-scan of patch). Lookup verifies actual selected key within <=32 fields. No additional scan of raw text to rediscover witness. Actual producer uses valid revision predicate; fixture supplies synthetic r1 only, not actual filesystem revision test.

This establishes material reachable charging-phase leverage, not acceptance of V2 because small controls still regress. No product/SDK patch.
