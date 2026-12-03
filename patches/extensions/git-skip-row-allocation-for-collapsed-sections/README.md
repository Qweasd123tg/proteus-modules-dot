# Git Changes: keep counts and check state, not file rows, for folded sections

Component: Proteus Desktop Extensions at `f7aaf9b4d7bcee5db27cb82579c9081d83efbaf9`.

Before, Git built a temporary vector of borrowed file objects for each section even when that section was collapsed. The header then traversed those objects again to determine the checkbox state. The grouping pass now keeps the count and checkbox state on the same projection and saves row references only for expanded sections. A partially staged file can still belong to both staging sections; conflicts still take precedence. File order, malformed/legacy flags, grouping, header counts, row decoration and action execution are unchanged. No additional cache.

- 66 Git extension tests passed on the exact base.
- Standalone native Git extension on inert protocol-4 HTTP fixture: all 73 stock frames and all 7 additional collapse, regroup, expand and check frames matched after JSON normalization. Identical read calls and same inert unstage request for the sole selected indexed path; no real workspace/Git writes or real accounts.
- In an optimized in-process A/B of the actual Changes row builder, 4,096 synthetic modified paths in one collapsed section: allocation bytes requested 67,180→1,548 B and additional allocator high-water 49,152→1,191 B. Same-core per-thread CPU medians 649.5→430.0 μs; median pair ratio 0.649 (middle half 0.607–0.729), 13 interleaved A/B and B/A blocks.
- For 24 ordinary expanded rows the paired ratio was 1.018 (middle half 0.972–1.059), no repeatable timing change. The empty row helper went from 35 to 53 ns in isolation, but the production tab bypasses the helper on empty input. No whole-app memory, UI frame, or Portable claim.
- Applying the ten carried Extensions patches, Batch32 Files, Batch33 Analysis and this patch in either order produces Extensions tree `fd87cf8cbd89f6df03246dcacb35566e86c5b1b7`.

Применение: git am 0001-git-skip-row-allocation-for-collapsed-sections.patch
База: f7aaf9b4d7bcee5db27cb82579c9081d83efbaf9
Коммит: 452822434e003b807e2e7b48f9ff7dccf2119787
Дерево: 36b296f33d198d91bc4261e2b368500450ae6e9f

Форматирование обновлено rustfmt 1.9.0 (Rust 1.95); изменения исходного патча, тесты и протокол не переписаны.
