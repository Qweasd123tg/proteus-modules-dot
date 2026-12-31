# Android ProviderPosition V2 — HOLD, not a numbered patch

Baseline Android `d62868be99f7be5d395549c96ee7f9185aade350`; exact candidate `34e18ba4fd48ec333b8e92de891c1762956205a31c33e9b0022530db1da511d9`, sole production path `gpui-lab/src/ui/settings/nav.rs`. Do not apply as an accepted optimization.

Hypothesis: `selected()` only needs provider position; old path calls full `locate()` and discards model position. V1 changed both methods and had an ordinary regression; its preliminary run timed out with 553/567 records, not counted. V2 keeps true locate source byte-identical and implements provider-only selected. Exact Rust 1.100.1 release opt-level=s, panic=abort, CGU16, no unsafe product change. Linux x86-64 source-linked standalone ELF SHA256 `64b3e0a9e1bb35371eb10f52ac3de71a8105133423daee73104fcf2cc2fcd6cb`, 4,527,352 bytes. Disassembly proves old direct selected calls full model scan (56-byte stride), new provider-only (48-byte stride). Old/new true locate normalized machine body (285 bytes) and direct batch (160 bytes) identical except verified address relocations. New model stride instruction crosses a 4 KiB page and 64 B cacheline boundary; old loop fits one line. Plausible layout effect, not proven.

Primary V2: 567 rows (21 cases, nine balanced A0/A1/B triplets), 27 same-count wall corroboration rows, 17 exact parity lines, zero primary CPU-zero samples. Selected ten-last CPU 57.01→9.16 ns, wide240-last 284.068 µs→9.00 ns (unequal iteration counts normalized; same-count wall direction corroborated). Wide cases are conditional synthetic legal catalog shapes, not actual app behavior or frequency. True locate ten-last, equal count: CPU 55.02→60.50 ns (paired +14.16%, 0/9 wins); wall 55.25→60.85 ns (+11.86%). Other primary true-locate controls neutral. Same-count wide fast candidate samples may have unaccounted schedstat CPU; do not infer CPU from zero.

Focused same-ELF repeat: 432 primary +36 wide rows, two logical CPU IDs4/6 (not proven distinct physical cores), nine balanced equal-count triplets, 34 exact parity lines and zero primary CPU-zero samples. Signed paired CPU changes for ten-last: CPU4 long +10.31%, CPU6 long +16.04%, CPU4 short +4.13%, CPU6 short +7.81%. Wall +10.01%, +13.03%, +8.67%, +13.40%, respectively. Not every subgroup reached the stronger predeclared ≥7/9 B-above-both and noise gate, but persistent direction plus original 9/9 loss warrants conservative HOLD. Absolute regression is a few ns in the isolated phase, not a reported application slowdown. Selected ten-last wins 9/9 both logical CPUs (~84–86%); no extrapolation to FPS, Android, APK or app. No native product test or device run, no provider network calls.

Reproduce with exact source fixture: `rustc --edition=2024 --crate-name provider_position_fixture -C opt-level=s -C panic=abort -C codegen-units=16 -C debuginfo=0 -C strip=none fixture.rs -o fixture-system`. Actual link placement can differ in another build, verify direct machine paths before measuring. The two runner scripts validate exact artifact/receipt identity; use a new unique output directory. No pin, contract or app branch change. Raw files retain original bytes, including CSV line endings. Do not compare Linux microbenchmark to app performance.

## Exact evidence hashes

- `candidate.patch`: 3687 B, SHA256 `34e18ba4fd48ec333b8e92de891c1762956205a31c33e9b0022530db1da511d9`
- `fixture.rs`: 12364 B, SHA256 `b50aa42a63db1eb7176fca8daaf0ecb6a69014fdc6ac80eabae0fd52ee0cfdf2`
- `run.py`: 5495 B, SHA256 `44f5ab8b711570260aa6ef2ddfa8047412bb93dd1b65d5424c93fe98e497fc05`
- `repeat-locate-v2.py`: 5785 B, SHA256 `f00c74e0d171a8e5534377cb89efcb3c6411692fcc0c88a7c37c216d0071aa64`
- `run-v2-20270101/raw.csv`: 37525 B, SHA256 `c58ac3b58749f441737418a0ddc1650f69d00c6c5aa54051dde1f2662369a98c`
- `run-v2-20270101/same_iters_wall.csv`: 1709 B, SHA256 `3d371d3bc398da1a8a364af0232189de64861b0c761c5e35ca56ad03543c4cbb`
- `run-v2-20270101/manifest.json`: 2882 B, SHA256 `c13dfd51d6b7f9fa2e18009f278ba4bf657ccf997e84009dc8fd4637568d3ab8`
- `run-v2-focused-locate-20270101/raw.csv`: 38744 B, SHA256 `c09616b5a1a281d819f8a79b370b8be10c0de669edbb4ee427da7fcf2c1cb59e`
- `run-v2-focused-locate-20270101/wide_equal_counts.csv`: 3511 B, SHA256 `ed23cfdc4b649d0c4b2a22b105ac5c29a7b428c7c5f9f3411caff9e40971348c`
- `run-v2-focused-locate-20270101/manifest.json`: 2033 B, SHA256 `0e269be674dcd549d8630104fffc922670aa424f97668d8da92e0eb967f692fc`
- `run-v2-20270101/parity.log`: 1615 B, SHA256 `da4da40b93f15ed6c78fc263b25a8342d7955e887e901dc02f933ac4eee82fd9`
- `disassembly.txt`: 27297 B, SHA256 `3780470dc3312852b796d80af5c78d32e88d18aa058b3013cd2d605d29e4531a`
