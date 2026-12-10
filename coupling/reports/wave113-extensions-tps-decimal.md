# W113 — TPS localizes the decimal separator in the formatted string
- Extensions source `9b9334bd89178befdd56abb57e3757fe5f511477`; clean target `packages/tps/src/sample.rs` blob `bd2f6a8a118e97751b63426672a421d8a08811e0` → `9c4d4cf71cd9cb08dfcccbbfa3a0461b1c974aac`. Companion `main.rs` blob `bafa3959dd0525a0de96e7bf1cc9382cfa981593`. Both were fetched by SHA and checked with `git hash-object`.
- Dot dedup base `35377cc88dc143c540e59e801b3b6201a8ed0317`. Optional stacked validation after #0364, which changes the separate latest-request selector. No prerequisite for clean upstream. Forward/reverse `git apply --whitespace=error-all` and recovered exact source checked; narrow target rustfmt check passed.
- Patch SHA-256: `432ec760d18460a94d3be1bb4294e9d74aca475c4f450853595298debf0d45e2`.

The localized decimal helper previously formatted into a String and unconditionally built a second String via global replacement. Rust fixed one fractional place yields at most one dot. Replace just that single ASCII byte with another of equal length in the already owned string. A tiny positive sentinel still returns immediately. Nonfinite values contain no dot and use exactly Rust's former spelling. Formatting, rounding, selection, wire order and the public SDK stay the same. In production the returned string is a temporary passed to the enclosing formatting operation, not long-lived state.

## Verification
Direct Rust 1.95.0 with the unchanged prebuilt exact SDK and its lock dependencies, HTTP enabled (not invoked); lock blob `73747c1308d3bdbe0171617922c07f2b5733299c`, SDK tree `0ee2ed793be8f56e2f365c4c1df3e24de2d4fc21`. Per variant 10/10 stock, 3/3 optimized dedicated tests, standalone and stacked. Checked production build with `-Dwarnings` each time. The differential evaluates 300,090 f64 inputs through the original formatting expression and each compiled helper: 200,000 raw bit patterns, 100,001 signed half-tenth rounding values, 65 values around the 0.05 threshold, plus 24 edges (subnormal values, max magnitude, signed zero, NaN and infinities).
179 exact byte-identical serialized widget bundles, including existing missing-model labels, populated and empty popups, tiny and large samples, Unicode model names and selected/unfiltered badge tooltips. All four wire logs hash `a7bbf61cc06cf7a382d1588b6c04c6dd50d1313be9158d08c83548518e3b1345`. All four native TPS binaries separately exercised three preview render frames via actual stdio SDK, including close/reopen, and matched `d1c0d287617ed715a7ebbc24040ba419bda9dd7bc3b0f5aac409c09538e07bb8`.

Synthetic local allocator instrumentation (calls including realloc, cumulative requested bytes):
| Scope | Calls before → after | Requested bytes before → after |
|---|---:|---:|
| Decimal 12.5 | 2 → 1 | 12 → 8 |
| Decimal 0.001 | 1 → 1 | 4 → 4 |
| Decimal +inf | 2 → 1 | 11 → 8 |
| Decimal f64::MAX | 3 → 2 | 1238 → 927 |
| Badge face (preview sample) | 11 → 10 | 413 → 409 |
| Badge tooltip (preview sample) | 9 → 8 | 709 → 706 |
| Popup (preview sample) | 91 → 89 | 7278 → 7271 |
| Empty popup | 66 → 66 | 6560 → 6560 |

Only per-projection temporary allocation removal. No GUI, full workspace Cargo, HTTP or providers were run; no FPS, PSS or startup claim.

[Числовой и виджетный тест](../diagnostics/wave113-tps-decimal/run.sh) · [Проверка кадров](../diagnostics/wave113-tps-decimal/run-preview.sh). Для скрипта укажите `DEPS` с подготовленными зависимостями Rust 1.95.0.
