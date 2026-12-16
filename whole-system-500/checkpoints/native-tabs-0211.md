# Native validation: #0211 (proteus-tabs)

This is additional evidence for an already counted patch. Campaign remains 265/500.

- Desktop source pin: `afd27a07d2e1910354bd951c8930ce8ea29b929f`.
- Built the actual `proteus-tabs` library in a reduced Cargo workspace before and after applying the 13 file sections of #0211 that affect the crate (39 hunks). Three GPUI caller sections were outside the test.
- `cargo test --locked --offline --jobs 2 -p proteus-tabs --lib`: **86 passed before, 86 passed after**, same named tests. Coverage includes nested layout round-trip and invalid shape rejection, focus, retargeting, pinned tabs, and close/reopen behavior.
- Rust/Cargo 1.100.1, LLD 23.1.5, Linux x86-64, Dev profile. Exact same reduced lock/feature graph for both sides; all 11 registry archives matched the upstream lock checksums.
- Feature graph SHA-256: `cd6699bfd88a993da91b89fe42ab67e11b979cfb68b5eee9ea35d067e0fddafe`.
- Reduced lock SHA-256: `fc5393aa82e908c864a2bfcf95fb22963b741f8fd71a8c32ad0c35e611166551`.

No full Desktop build, window launch, or performance comparison in this check.
