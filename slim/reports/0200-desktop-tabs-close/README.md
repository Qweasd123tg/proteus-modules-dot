# 0200: Desktop — one tab extraction path

Base: Desktop `19d44da359ef4827deb4bca2c02649a86b19e731`. Close records history before using the same extraction as transfer. Transfer does not write close history. Among history, open and ops, direct dependency edges drop from five to two and reciprocal pairs from two to zero. Public API and persisted layouts are unchanged. Product diff: +12/−14.

All four trees (base, patch, #0196, both) passed 86 crate tests, 72 persisted-layout cases and 608 lifecycle cases. External results were byte-identical. Git apply/reverse and rustfmt passed. No full Desktop or GPUI run, no speed or memory claims.

See [source identity](source.json), [crate tests](tests.json) and [comparison matrix](matrix.json).
