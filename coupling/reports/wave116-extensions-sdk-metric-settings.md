# W116 — verify moving owned metric settings choices
- Exact Extensions base `9b9334bd89178befdd56abb57e3757fe5f511477`, SDK src tree `0ee2ed793be8f56e2f365c4c1df3e24de2d4fc21`. Changed `sdk/src/ui/metric_badge.rs` blob `03fdc48a3f775d54bcec9edc5f8ce5ed4116418f` → `45d90de6962a12b47d0f422fc66934741fd8643c`.
- Exact Dot `cbc48ee56ec1755967311081a70dfa2b4da20b9e`. Promote existing source-only `coupling/candidates/sdk-metric-badge-move-owned-choices.patch` without counting/applying it twice. Byte-identical patch, SHA256 `d223debbe27dadb55505d5028bd22e2fc6fc1c63f6a6325007c2cdb76cbd4aa9`. No prerequisite on clean upstream. Optional cumulative path upstream → #0157 → #0397 → candidate; both modes strict forward/reverse apply and exact restored source checked.

Metric settings already create fully owned arrays for hide-if-empty and optional ring-display choices. The by-reference widget builder copied each value and label into the widget. Give the arrays to the existing `select_owned`, preserving all choices, labels, value types, selection, reset conditions, property key order, and action identifiers. No public API, preference state machine, or app source changes.

## Verification
Rust 1.95.0 direct build of full SDK with locked HTTP feature dependencies and `-Dwarnings` (lock blob `73747c1308d3bdbe0171617922c07f2b5733299c`). Stock SDK 103/103 before and after, 104/104 each with optional stack. Exact Context (src `246ed4486c979d9dd27b11116f30398bb9847d41`) and TPS (main `bafa3959dd0525a0de96e7bf1cc9382cfa981593`, sample `bd2f6a8a118e97751b63426672a421d8a08811e0`) tests 5/5 and 10/10 respectively on all SDK variants.

Actual optimized native Context and TPS extension processes emitted 148 settings page frames each per SDK variant, 1,184 total. Fixture covered both visual-preference support flags, both ring feature flags, missing, null and mistyped preferences, all three valid ring choices, reset buttons, and two independent windows sharing the same synthetic session with one window revision advanced. Every field, order and byte matched before/after (Context combined SHA256 `add7b2ee40b87480fdf9922f5cdf7ef7cff5f123f3deecacb94de02a7ec8573a`, TPS `17a1b5a78ebf70002cacbf4b70d90fbd4cb8c153f11c23ce29011c5fed3c77d4`). Protocol 4 stdio only, no server, user preferences or GUI.

Isolated optimized allocator instrumentation around the pure SDK page helper (alloc/realloc calls, cumulative requested bytes); exact JSON for all four combinations:
| Page case | Calls before → after | Bytes before → after |
|---|---:|---:|
| Default show, no ring | 45 → 43 | 3297 → 3261 |
| Default hide, no ring | 45 → 43 | 3293 → 3257 |
| Default show, with ring | 97 → 89 | 6995 → 6858 |
| Default hide, with ring | 97 → 89 | 6991 → 6854 |

This is settings-page allocation work only, not application RAM, latency or FPS. No full workspace Cargo run.

[Проверки SDK](../diagnostics/wave116-metric-settings/run.sh) · [Проверка кадров](../diagnostics/wave116-metric-settings/native.py); `DEPS` указывает на зависимости с исходным lockfile Rust 1.95.0.
