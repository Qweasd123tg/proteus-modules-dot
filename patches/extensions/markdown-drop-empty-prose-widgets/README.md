# Markdown: keep empty prose boundaries without storing empty widgets

Component: Proteus Desktop Extensions at `f7aaf9b4d7bcee5db27cb82579c9081d83efbaf9`.

Empty prose remains in the retained segment list, preserving source, IDs, prefix indices, exact-match reuse and reclassification when reference definitions change. Only the invisible widget is discarded at the end of prose conversion, using `Option<Arc<Value>>` in the existing segment with no separate cache. Previously the worker kept that widget and checked the JSON type plus trimmed HTML of every retained segment whenever it assembled a root. The same predicate now runs once per newly converted prose segment. Code and math rendering, stack gaps, reference resolution, errors and wire output are unchanged.

- Exact checkout: 58 unit + 3 real-process tests passed. Combined pending Extensions tree: 59 + 3 passed. B35 prepared-artifact streaming probe also passed on both baseline and candidate, two cases each.
- Real native Markdown workers with synthetic sources: all 2 stock and 28 additional normalized protocol frames identical, including blank reuse and empty→visible transitions, CRLF fences, streaming/warm vs cold, references changing, math-provider changes, plain-text transition, unsupported surface fallback, close/reopen.
- Retained renderer state after rendering and dropping the emitted root: 512 fenced blocks separated by blank lines, 866,064→619,934 B (−240.4 KiB); 16 fences, 27,495→19,362 B. First-render allocator peak unchanged (6,187,008 B for 512 fences); these are stage allocations, not worker or app PSS.
- Release timing of repeated `Document::root` construction, not parsing or encoding: 512 retained fences median 75.8→10.1 μs, paired ratio 0.149 (middle half 0.136–0.172); 16 retained fences 2.23→0.39 μs, paired ratio 0.189 (0.170–0.214). Four pinned runs of 13 interleaved pairs each. Ordinary cold short text showed no repeatable difference, paired ratio 1.018 (0.917–1.118), with identical measured allocations. No full UI, FPS, or end-to-end latency claim.
- Applying the existing ten Extensions packets, Batch32–35 Extensions and this patch in both orders produces the same Extensions tree `5427a017b86d8aacd893fa7a8c0a3140085decc3`.

В исходной совместной проверке с ACK-фикстурами все десять нативных проверок протокола также прошли на изменённом Markdown и действующем/старом SDK.

Применение: git am 0001-markdown-drop-empty-prose-widgets.patch
База: f7aaf9b4d7bcee5db27cb82579c9081d83efbaf9
Коммит: aa21ac6afbae1ada8c43e74c0e3ca5a2132e3fa8
Дерево: 0c6ccd2536b6383a71fc7ea7c9f25732c67a5128

Форматирование обновлено rustfmt 1.9.0 (Rust 1.95); изменения исходного патча, тесты и протокол не переписаны.
