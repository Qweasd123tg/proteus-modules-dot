# Quota: a nearly untouched window should not read as completely full

Upstream Extensions `ae71d632df28529516de7e886ac72f80bac494a1`; Dot baseline `efb680506bf8fb93c1ce9b332cb5d1dcf89b48db`. Earlier #0194 handled a tiny *positive remainder* rounding down to zero. This fixes the other endpoint: when the computed remaining percentage is slightly below 100, one-decimal formatting can falsely show a completely unused quota.

For remaining values in `[99.95, 100)`, the shared badge/detail caption now reads `>99,9%`; exactly 100 remains `100%`. Only the display text changes. No changes to quota calculation, reported numbers, ring/progress values, enforcement, external calls or schema.

- Native Rust 1.95.0, exact package and cached locked SDK dependencies: **16/16 unit tests and 9/9 stock process tests on each revision**. Expanded the existing paired badge/popup test rather than adding a parallel one. Strict whitespace apply check on the unmodified pinned export passed.
- Real compiled Quota process over stdio + loopback fake HTTP provider, protocol 4: fixture reports 0.01% used. Old badge title: **Лимиты: осталось 100%**; new: **Лимиты: осталось >99,9%**. Its per-window tooltip matches, and the numeric ring is **99.99 on both**. No external provider, desktop window or performance measurement.
- **12,504** differential serialized frames, covering 0 through 125% in 0.01-point steps and immediate floating-point neighbors of the rounding boundary. **12,497 byte-identical**; on the remaining **7** only the expected caption changed in the badge title, tooltip line and popup node. Numeric remainder, progress, ring and all other bytes matched. The test checks the computed representable remainder; it does not change floating-point subtraction or claim additional provider precision.

Patch SHA-256: `cc2dd73fb8219d7ce26c0483a8d7d0462ed4102f51b7a4603381d9227a2bfa2f`. Stock package command: `cargo test --locked -p extension-quota`.
