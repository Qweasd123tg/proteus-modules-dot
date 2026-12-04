# Append mixed Anthropic instruction groups without a second string

Modules base `d552c43e8e3e021b3a32e82e9297be2a4ec0772b`.

When canonical instructions and legacy System message parts are both present, retain the same order and separators and write the legacy parts straight into the final canonical buffer. Keep the original join for legacy-only requests. Preserve single empty parts, double/trailing empty delimiters, UTF-8, normal/cache/stream HTTP bytes and cache tags. No provider requests were sent.

70 targeted native Anthropic adapter tests passed on each side. One out-of-scope continuation test requires a prepared storage worker and was excluded from both runs. The raw request test compares four cache/stream combinations on a mixed fixture with 512 KiB per group. Isolated Rust allocation meter for joining (not send or RSS): 2,097,230→1,572,940 requested bytes; same resulting text; legacy-only controls unchanged. No provider latency or application memory claim.

Применение: git am 0001-anthropic-append-mixed-system-parts.patch
База: d552c43e8e3e021b3a32e82e9297be2a4ec0772b
Коммит: 972e7b0afa058324e6d8c985c8dbf843743a5b2e
Дерево: 5a018ecf854105020b669ede7fc7c266aa17fa36
Компонент комплекта: modules
