# Reuse owned strings for ordinary Anthropic stream text events

Modules base `d552c43e8e3e021b3a32e82e9297be2a4ec0772b`.

Parsed SSE events already own their text strings. Move them into the exact same filter and event paths rather than borrow and copy. The unchanged common-text branch returns the original buffer, which is still copied as needed into the final response history; the fallback parser, pending state, filtering decisions, error/ordering, and final output are unchanged. No wire or public contract changes.

71 focused native Anthropic adapter tests before/after, including the same 300+ KiB multiline Unicode start/delta fixture and empty delta (event order and final bytes preserved). One separate continuation test needing a prepared Storage worker was excluded on both sides. A test-only isolated allocation probe for the unchanged common-text filter check saved 1 KiB, 64 KiB, and 512 KiB respectively on these input sizes; output kept the original owned buffer. This is not whole-turn latency/RAM or a provider measurement.

Применение: git am 0001-anthropic-move-plain-delta-owner.patch
База: d552c43e8e3e021b3a32e82e9297be2a4ec0772b
Коммит: 4f4d00031bea3bf9db23efd7a1d56a219b7a2a4b
Дерево: 99eb1793b7b63001590488cb5618cf7d89fbaf72
Компонент комплекта: modules
