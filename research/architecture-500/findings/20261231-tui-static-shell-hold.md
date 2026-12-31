# TUI static Shell sibling snapshot — HOLD (no numbered patch)

## Exact source and question

TUI `ce0fb189766649bf7780018b6e11c98e517b1fb9`, accepted cumulative source through #1412 (DOT PR3213). Review-only product V3 SHA256 `133c74d38ff52c19f145a3392cd196011d82b3c7661130b3d9d6c53d46056bbd`, patch-id `564c60bd901f7ea34e9730119ada30aa02f4e6f1`. Modified `packages/cli-rs/crates/{store/src/{changes,messages}.rs,tui/src/routes/session/{messages/list,tools/shell}.rs,tui/tests/all/tools.rs}` only. It extends the existing #1303 pure append witness to short physical siblings while preserving the old ordinal API, then uses a checked immediate revision successor and same prior Call ID to skip repeated raw equality/materialization on exact large static completed Shell output. A 64KiB threshold, no live/named/background session, one pure CONTENT message change, no mixed/broad/retarget/shape change, preserve permissions, status, error, resize, paint, selection and fallback. No raw pointer, vendor change, ABI, new broad cache or pins. Source peer GO and native parity do **not** establish a performance win or prove branch hit counts.

The legal range matters. Modules shell output defaults to 10,000 tokens ×4 raw bytes; explicit 50,000 tokens permits up to 200,000 raw bytes. Core `608f…`, `crates/proteus-core/src/core/bound_tools.rs` blob `d37102edb5f73bd78854c8bcee31c118d43ad483` lines 27,551–589 restricts total output to 200,000 bytes before `ToolFinished` (also documented in `docs/guides/security-and-policy.md:331–337`, no override found). Live TUI bridge `crates/proteus-tui/src/live.rs:137–160` emits printable single text executed result without ordinary top-level module metadata; `history.rs:265–311` has analogous completed output. The common fixture uses a valid ASCII 61B wall/exit/output header and body lengths 39,923 /199,907, totaling **39,984 /199,968 bytes**, respectively, below both relevant raw and Core limits. These are representative synthetic headless product-shaped fixtures, not captured live traffic. Older 1MiB module-only and 2MiB stress are not ordinary delivered results under this Core cap. Both native images used the identical fixture-only overlay SHA256 `e7a580918eb34d5a0a4b11eeb4a18c30901c655a08b6fa82b6a8416685561f95`, only `tui/tests/all/perf.rs` blob `879d450a3ed10fc2ba2b04f94adb79bb25263be8`→`ee8402ceea6cf62b2e7a50c7a081b98d57ac19c7`. Two completed-shell-before-text scenarios each perform 200 sibling updates. Source hypothesis upper bound 199 adjacent hits ×199,968B = 39,793,632 logical comparison bytes, not observed hit counts, actual hardware loads, memory savings or a measured acceleration. Dedicated counter overlay was not run.

## Native verification and benchmark

Both images freshly built with pinned Rust/Cargo 1.100.1, existing native TUI environment, `CPATH`, `OPENCODE_PERF_SITES` and diagnostic flags unset, job1: `taskset -c 7 cargo test -p opencode-tui --test all --no-run --locked --offline`. Alegal = accepted composition + fixture only; Blegal = same + product V3. A source diff `ff022246d0184530aa87aa70edd15d315d25c0b3fb7161ecec06cf66e919e385`, B `52ee3c2fe75b243676005df51279667c5c72bbc2c8907eafe606a1f5e3ee92a8`; outside candidate `16cf48b586c4cda6361c1b409eea15daa0a2af8888a718b7b3396af2b56c19ad` identical. A ELF `d6e4b83fac01bdb90958f3bf340c8f4157dd32207dd017f6dfe9ffea3ff0c890` (235,389,920B); B ELF `cec4fb9cb99137a21aa96e2f193cf83cc853435e57a05abf38a9fca00c6952f0` (235,443,008B). Build 363.64/329.62s, compiler child RSS max 1,807,828/1,774,296KiB (not app RAM). Lock unchanged. 15/15 B native targeted functional tests passed: new static raw copy/ANSI, whitespace shape, gap, resize, selection, tool replacement/remount; existing named/background/live/stdin Shell, permission/theme, generic/read/unknown/full output, claims, fault/unclaim/images. No Store/Shell unit link or test-run claim.

72/72 benchmark processes passed, exact `perf::tool_stream_explicit_shell_200k` and `perf::tool_stream_default_shell_40k`, each `taskset -c 8 <ELF> --ignored --exact <test> --nocapture --test-threads=1`; 12 paired triples/scenario, ordered A0/B/A1, B/A0/A1, A0/A1/B rotating; fresh private HOME/TMP/XDG, no instrumentation trace, no concurrent compiler/benchmark. Both native tests report 200 updates in the UI phase. Total sampled process wall 180.733s. `A` is median per-triple A0/A1 arithmetic mean; `B` median observed B; paired delta = median `B / A_center - 1`; A/A spread = median `max(A0,A1)/min(A0,A1)-1`; wins = strict B < A_center (n=12). **Independent medians are not the paired delta.**

| Scenario / metric | A | B | Paired delta | Wins | A/A spread |
|---|---:|---:|---:|---:|---:|
| explicit 199,968B UI CPU ms | 1956.131 | 2088.650 | +7.29% | 4/12 | 25.44% |
| UI wall ms | 2004.460 | 2155.872 | +8.48% | 4/12 | 27.42% |
| external CPU s | 2.330 | 2.433 | +4.50% | 4/12 | 18.69% |
| external wall s | 2.410 | 2.492 | +4.63% | 4/12 | 20.46% |
| UI allocations | 60,440 | 61,123.5 | +0.19% | 6/12 | 1.27% |
| UI allocated bytes | 16,695,975.25 | 16,894,669 | +0.03% | 5/12 | 1.38% |
| UI peak bytes | 93,753 | 93,753 | 0.00% | 4/12 | 0.05% |
| UI retained bytes | 27,675 | 27,675 | 0.00% | 4/12 | 0.17% |
| malloc peak/retained | 176,372 /150,772 | 175,432 /149,240 | −0.41% /−0.48% | 8/12,7/12 | 1.58% /2.13% |
| default 39,984B UI CPU ms | 1769.553 | 2172.252 | +11.01% | 4/12 | 7.98% |
| UI wall ms | 1804.901 | 2249.111 | +11.08% | 4/12 | 7.74% |
| external CPU s | 2.117 | 2.535 | +13.13% | 3/12 | 12.42% |
| external wall s | 2.179 | 2.640 | +13.72% | 3/12 | 13.61% |
| UI allocations | 60,674.75 | 60,867.5 | +0.40% | 3/12 | 1.40% |
| UI allocated bytes | 16,756,996.25 | 16,821,494.5 | +0.33% | 3/12 | 0.90% |
| UI peak bytes | 93,753 | 93,753 | +0.04% | 1/12 | 0.00% |
| UI retained bytes | 27,675 | 27,675 | +0.13% | 1/12 | 0.00% |
| malloc peak/retained | 177,052 /151,536 | 176,912 /151,176 | +0.28% /+0.35% | 6/12,5/12 | 0.92% /1.71% |

Explicit UI CPU B/A range 0.6302–2.1062, A/A 1.0129–1.8999; default B/A 0.7827–2.2790, A/A 1.0345–1.5758. No material legal target win. Default directional slowdown means ordinary nonregression cannot be certified, but high A/A noise prevents attributing the exact loss magnitude to this source change. Retention unchanged within noise. Sampled process RSS/HWM paired medians −0.11% explicit /−0.23% default, not PSS or whole-app memory evidence. No separate plain/short ordinary suite, pure stream, stress-only, diagnostic or Store/Shell unit run after failed primary gate. No release/FPS/whole-app claim. **HOLD, no count, no product patch publication.**

## Evidence and restore

SHA256 artifact names (internal artifact paths not part of reproducibility):

| Artifact | SHA256 |
|---|---|
| native-range-config.json | `69ae4a28f090a8f1c8caacc12eafc737a03bd7f5216e6118f07690bba525066b` |
| native-range-build.py | `0685b6a8e42fc426af3936106ff5583395cb62686ce77b896e4fbcb715908d70` |
| native-range-run.py | `8057f65a771ba92f79d8c49885f0417881ce990f67c32dce62d4039b600bf94f` |
| Alegal manifest | `b5190005b4159161eabb24a45ca8c6c4a620fbba24b32466e2bac666c155273f` |
| Blegal manifest | `59e9839dd1996af4a680a258e41565ad2d2072c65e24b84a80608aa2140c81f4` |
| Alegal build log | `3423e5bd625c9d476ca082703be0b501f324e2cb15b0282a758b62386153beef` |
| Blegal build log | `74603cbeae327c41857a6d82322c3ad56e82cd8ad7c1b0a83bf7c2efb69edaef` |
| Alegal resource log | `34ff84582949ebb917bd661eb98dc17221b30cace284cb2adfcf0ab80a87b1e0` |
| Blegal resource log | `3f4230a6aec5f576e85fd7e5a511aa050862a0e24a918d5813fab57e92c87ac9` |
| primary manifest | `3b7ff2a6446c60affa8cfed2709710298cf40aa490a76f58045c01b632a24223` |
| primary raw 72 results JSONL | `8806365f4dd0a45a9154df73a56b84cb118daa5cf02447e4857883c8af9bbca1` |
| primary summary JSON | `c471c5c25185b0509d0f5ee088f66ac0e5624729e0ffe4edc6df734bcc04e2d4` |
| functional manifest | `86d984b08425999f92c8fefdd958631959fe4e9f3c1bf9334f0da1ed5a1d29f3` |
| functional raw 15 results JSONL | `0695126eb5ec4633a1b2421ac0bb766459e4fc151307bf973ce0a6817657696b` |
| functional summary JSON | `d192f0ea91fab9708b9d128e195bdc3d0008bfe6796989973bdcff6c4399c3a8` |
| restore manifest | `26443dcb2c60e50bb8ef5a31b8de3b86d454c6684066bf37f45ab1d9985428af` |

Restored exact accepted source: reverse candidate and verify Alegal source/status and original five preimages; reverse fixture and verify baseline HEAD, six preimages, clean whitespace/forward applicability, accepted diff `2537c24cad2e2b9f3f4132933d606fb49611b09f5c6c3dcd5b3ff9a52cfb3347`, status `ff29cefba9289323c26f85f8a61f3f28617f68edddc1699ac6bb5e1e05007e43`, lock `09771dfa222e7ebdd07d001c254871ce5e83a7992c5b4be0cc0e7ee5bd36f5c1`. Original accepted A ELF `60d094b7b558895cf07141eaa4b534a6fbde62d53c55a3b5ca020f3ba14b772a`, exact inode 145367 and size235,383,352B restored by same filesystem no-overwrite move. Both Alegal and Blegal binaries preserved with original hashes/witnesses; no deletion, compilation or additional measurement. Source/fixture are rejected experimental evidence, not accepted product patches.
