# 0230 — Reuse the existing model profile projection on rebind

Core `f39b64d1ba4894127571ffea32c156d0037a9b8b`, SHA-256 `19a3455ed760aa96fa9203d80b35c5c5bf4753090d56c8fd9170aaa476e718ed`. The switch path now borrows the matching alias until assembly and projects defaults from the already updated profile. It still prefers the active matching alias, then the first configured one. Admission errors, overlay and subsequent validation remain separate. Product +9/−23.

Rust 1.100.1 scoped native A/B of 804 exact cases, 3,363,261 equal bytes. Exercises real preparation, overlay and validation with an observing synthetic assembler/catalog. Checks alias choice, source immutability, and zero assembly/clone on the no-route rejection path. No real adapter, HTTP, GUI, full Core build or memory claim. Exact Git apply and reversal verified.
