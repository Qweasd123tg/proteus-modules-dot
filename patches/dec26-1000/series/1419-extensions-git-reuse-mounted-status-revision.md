# 1419 — Extensions Git Changes: reuse mounted row owner across revision-only status refresh (V2)

**Gate PASS: exact isolated phase + focused same-image repeat + full locked native Git package.** Product baseline Proteus-harness/Proteus-desktop-extensions `3c7dc2ac7e807c42d93db4c94d3239df0113e9bb`, tree `229ba2e8221ec6d3e3bd3cd3d9a1bf01ef761840`. Candidate only `packages/git/src/panel.rs`, preimage `15cd0fac314ba2dc1eedeac86262b6f8f1b23422` → `df73fcf1ec904e586f70cd554b77c5d1048894d8`; patch 12,833 B SHA-256 `7db909dad8f05d279e601647deaf1538db3a545b70131d12f4347c7807237e39`, stable patch-id `98a814d662d47f8f7ce147bba1717d0b4a8b005f`. Exact forward/reverse and extracted source identities verified. No protocol, host, SDK, dependency pin, contract or product branch changes.

## Architectural cut

The existing mounted owner is weakly referenced by the Git model and held strongly only by mounted roots. A new detailed status snapshot can change a per-path source revision without changing any displayed field, counts, menu, order or selection. Previously this made the mounted projection's equality test fail, allocating a full replacement tree even though its display wire and retained owner size were identical.

Keep the original exact comparison for fewer than 128 entries; for wider inventories admit only current canonical ordered Core Change records, exact displayed fields, legal status/staged/unstaged and revision types. Exact equal legacy/reordered records still use old equality; unequal malformed or reordered records, real semantic change and hidden inventory retain old fallback. On revision-only equality, rebind the existing mounted row owner's snapshot witness. The full fresh status (including revisions) is still installed and the existing working-diff revision invalidation runs first: no stale diff, hidden token, or invented owner. The real Git Changes status poll interval is five seconds while relevant (extension main.rs:32, 967). Desktop-pinned Core d897559b, crates/proteus-core/src/app_server/http/workspace.rs:17–18, caps status inventory at 1,000 and raw command read at 512 KiB; git/status.rs:40–50, 63–70, 161–179, 260–272 defines the actual ordered Change record, enum, revision production and bounded porcelain read. The fixture respects those limits; 512 KiB is the raw command bound, not the projected UI wire limit. Revision-only recurrence and frequency on users' workloads are not measured.

## Exact isolated phase

The fixture extracts actual before/after Git projection, actual SDK SharedTabbedTree/render-key comparison, and legal Core Change rows. It retains the real previous row owner through complete projection, checks exact wire in separate parity mode, measures precise thread CPU and wall clocks during replacement, and keeps Counting allocation tracking separate. Does not time the full Host envelope, SDK HTTP receive, Git process, Desktop app, rendering, or transport. System and Counting independently linked from the same locked graph. Rust 1.100.1, same CPU5, serial compilation; 17 dependency artifacts / 33 files and 19 registry archives independently verified. Fresh phase V2 failed closed because its minimal graph omitted the original `memchr` default feature; V3 fixture-only direct pinned memchr restores exactly that feature, all other actual dependency features unchanged. No accepted V2 results.

| Legal input | Median CPU A → B | Median paired CPU B/A | Requested extra peak A → B | Allocation/reallocation calls A → B |
|---|---:|---:|---:|---:|
| 128 entries, one revision | 1.223 → 0.0280 ms | 0.02390 | 1,027,348 → 0 B | 14,795 → 0 |
| 1,000, first revision | 12.286 → 0.2677 ms | 0.02108 | 8,004,203 → 0 B | 115,371 → 0 |
| 1,000, last revision | 13.229 → 0.2704 ms | 0.01960 | 8,004,203 → 0 B | 115,371 → 0 |
| 1,000, all revisions | 13.126 → 0.3864 ms | 0.02982 | 8,004,203 → 0 B | 115,371 → 0 |
| 1,000, Staging split + selection | 17.958 → 0.4089 ms | 0.02268 | 10,688,850 → 32 B | 155,471 → 1 |

All targeted primary cases: 9/9 B below both A controls, 100% identical output. In 1,000 Status rows, 1,001 rebuilt slots → zero, 1,175,017-byte projected-root wire equal; Staging split 1,336 rebuilt slots → zero, 1,570,908-byte wire equal. No change in retained requested-live owner bytes for any measured case. Peak above existing mounted state is allocator-accounted temporary capacity, not process RSS/PSS or end-to-end memory; no wire-size or frame-rate acceleration claim. Measured legal target improvement is approximately 97–98% phase CPU / 46–49× by separately computed A/B medians for 1,000 single-revision cases. Each paired B/A uses arithmetic mean of the two controls in that triple; ratios reported separately from independent A/B medians.

## Controls and predeclared repeat

Primary: 20 parity scenarios × two allocator images = 40 exact records, 32 Counting records, 432 System timing observations (16 scenarios × nine balanced triples × three), total 504. All row-output, rebuild/slot, release and allocation invariants exact. 127-entry revision, all collapsed, unchanged small/medium/large, semantic edits, reorder, unknown status/field and length-change controls retained original result. The primary 1,000-entry late semantic mismatch was adverse: CPU 12.706 → 14.015 ms, paired CPU +11.03%, wall +10.78%, A/A spread +4.06%, only 2/9 paired wins. Native was HOLD; this result was retained. A focused predeclared same-System-ELF repeat interleaved four scenarios with 12 balanced triples each (144 more System observations). No new code, compilation or allocator method.

| Repeat / 21-pair combined | Repeat median CPU A → B | Repeat paired CPU / wall B/A | Combined paired CPU / wall B/A | Combined paired wins |
|---|---:|---:|---:|---:|
| Late semantic edit | 12.992 → 12.680 ms | 0.96179 / 0.96642 | 0.99240 / 0.99587 | 11/21 |
| Early semantic edit | 12.617 → 12.871 ms | 1.00133 / 1.00202 | 1.00009 / 0.99864 | 10/21 |
| Same 1,000-entry status | 0.2575 → 0.2594 ms | 1.01822 / 1.01814 | 0.99334 / 1.00725 | 11/21 |
| Last revision only | 12.747 → 0.2557 ms | 0.02038 / 0.02036 | 0.02004 / 0.02004 | 21/21 |

Late semantic repeat 9/12 wins (six below both, two above both), A/A spread 1.05874. The original adverse result did not persist and combined ordinary medians are near-neutral. Same-1,000 repeat +1.82% CPU/wall is mixed (A/A spread 1.02420; seven B above both), combined CPU −0.67%, wall +0.73%. The predeclared sustained >5% adverse CPU+wall, ≥8/12 adverse CPU and combined adverse criterion is not met. This is **no demonstrated stable material ordinary regression**, not proof of ordinary acceleration. Revision-last repeat 12/12 below both, minimum sample 23.76 ms, 21/21 primary+repeat paired wins. Source-phase GO; independently verified native gate is documented below.

## Reproducible evidence

Fresh fixture source manifest `86901ce5ad3a6974f97576cc0f8d2685a0c27d63e34961674f689d4ced66df38`; exact dependencies `152515b0a79a23d885d2d70ae27dbd2ef324bbeefae8ed41621deb2eb0cad0a1`; System ELF 694,680 B `0fe84f46fcce2b6acddd8122833de85fb3358cd29653e51ea148101a9edb0ae4`; Counting ELF 722,976 B `bcfbd4bed62e867e30c03c7b0caa85452f124dc046428c302119c1a672f96ad0`. Original extension Cargo.lock SHA-256 `7a7fb7240f089d6aa5f8567d2ee90829724d4e80bce0a9d73bae76bb76b9c39a`; V3 phase-only lock `45d23e01f5a6cdbfcc0db03efdadff00b63723e1041886ca449dc536bbe2cfd1`. Primary raw checksum `5ca28bccfbef56500d80538dbaf5f45e5d0ee1e26d8bbd0d1661e219e01a6bd3`, completion `6e5bafa8b4027f79ec09d8f07c9578c5e63d2a2f90371a0d3f2691418a6990a4`. Repeat raw checksum `ae2b3d5a1a74a083b520302516185f54a3cfd86cf6fb4069ed9eac68e102066a`, completion `1de59e8ea608d677d4fcf532cc72bf9807086195ec2b93e4ed4fee459bec6b42`. An independent audit rehashed the source, generated modules, lock, exact registry and compiler artifacts, both receipts and raw logs; it recomputed all 16 primary and four repeat/combined summaries from raw data and checked all 648 records.

## Native package gate: PASS

Fresh isolated detached checkout at exact Extensions `3c7dc2ac7e807c42d93db4c94d3239df0113e9bb` / tree `229ba2e8221ec6d3e3bd3cd3d9a1bf01ef761840`. Applied only the exact candidate patch. Root followed repository AGENTS: `cargo test --locked -p extension-git --release --jobs 1 --no-run --message-format=json-render-diagnostics`, Rust 1.100.1 (`20ddd01716a87c0fcf06ae4752d85a4abc15bcdf`), fresh serial CPU5 build, actual original workspace lock, no feature/pin overrides. Native compiler-artifact graph: 26 dependency libraries/proc-macros, 51 files independently rehashed; 27 downloaded pinned registry archives verified, 24 in the actual selected package closure. SDK default http-api, ureq default disabled, memchr default/alloc/std, serde_json preserve_order all confirmed. The actual product Git binary (2,067,032 B, SHA-256 `c60d1fb5eef241d0b29638d7d323dac759ab6293e6cd7f20f2a549ce20c0af37`) and eight fresh test ELFs independently rehashed. Unit ELF 3,980,360 B SHA-256 `be8e99d56ebf84f872a8bfc3c1c83a48e93141c925050dddd8d6f55eb5d28839`.

| Native test target | Passed |
|---|---:|
| git unit | 184 |
| branch_history | 2 |
| commit_idle | 2 |
| diff_revision_controls | 2 |
| graph_lifetime | 6 |
| history_notice | 1 |
| inspect_shared_paths | 1 |
| worktree_page_refresh | 3 |
| **Total** | **201** |

All 201 expected test names matched the actual fresh executables' registered rosters and all 201 terminal test outcomes from raw logs, zero failures, ignored, or filtered tests. This includes both new panel tests, `mounted_change_revision_only_comparison_is_narrow_and_ordered` and `mounted_change_revision_only_reuses_rows_but_expires_the_old_working_diff`, and 17 integration tests launching the actual freshly built Git process against a synthetic loopback app server. The existing worktree controls, graph/history lifecycle, revision-related diff invalidation, exact wire and root owner lifetime tests passed. Independent audit rehashed all 41 completion files, 19 command receipts, all original list/test logs including the large unit synthetic output, exact registry/ELF files, and the locked toolchain files. Serial build 117.343 s; tests 87.032 s in aggregate (not product performance timings). All resource floors passed.

Native guard SHA-256 `f5260bf863ccae98fb5e5d73e47ea43267a28ff65f4d56668e26c6ccc8236fd4`; expected roster SHA-256 `e853f917943e0a3215ac7be02979a296729f0205c198e080711eb350d12b3b37`; exact completion SHA-256 `12ca1f112f519d2aab6692db614263ec47e3bcd6870196572f03b77cd37d0181`. Full exact forward/reverse in three declared-offset hunks independently reproduced from restored checkout; clean detached source/index and exact preimage/lock restored. Remote Extensions main still exactly 3c7dc2ac. Native tests establish package-level semantic and synthetic process/HTTP compatibility only. No release installation, live Desktop FPS, GPU, startup, complete Git/IPC latency or process PSS/RSS claim.
