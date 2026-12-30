# Proteus DOT — 500 architectural research sketches

Goal: make Proteus lighter, faster and simpler by removing whole unnecessary stages and recurring work, while preserving modularity, safe Rust, compatibility and exact behavior. BamboUI and FTLC are inspiration, not migration targets. The supplied x86-64 rewrite screenshot is anecdotal, not an equivalent benchmark.

Independent A-series; not counted as accepted DOT production patches. Every sketch includes actual source revision, paths, current cause, minimum work, design/pseudocode, equivalence and A/B proposal, permission boundary. Status changes to tested only with actual evidence. Cross-owner contract/vendor/Forge changes require explicit prior agreement. No product app branch pushes.

First batch: A0001–A0017. Next research cycle starts A0018. The diagnostic companion for A0001 is a smoke-tested measurement helper, not GPU evidence.

Primary sources: [BamboUI benchmark](https://bamboui.art/docs/benchmarks/vs/gpui/gpui/), [retained updates](https://bamboui.art/docs/guides/retained-updates/), [FTLC](https://rysana.com/ftlc), [FTLC differences](https://github.com/rysana-os/ftlc/blob/master/docs/differences.md), [FTLC command line](https://github.com/rysana-os/ftlc/blob/master/docs/command-line.md).

| ID | Sketch |
|---|---|
| A0001 | [Выбирать только реально нужный графический драйвер](series/A0001-vulkan-driver-admission.md) |
| A0002 | [Не перезагружать неизменившиеся массивы GPU](series/A0002-gpu-dirty-spans.md) |
| A0003 | [Одна цепочка роста текста вместо копирования всего префикса](series/A0003-revisioned-source-appends.md) |
| A0004 | [Согласованные изменения дерева вместо полных снимков](series/A0004-revisioned-view-tree.md) |
| A0005 | [Убрать HTML как внутреннюю промежуточную форму](series/A0005-semantic-rich-text.md) |
| A0006 | [Один авторитетный разбор Markdown вместо повторных парсеров](series/A0006-single-markdown-ast.md) |
| A0007 | [Развязать обновление строки и большого Chat entity](series/A0007-desktop-row-revisions.md) |
| A0008 | [Не проверять всю форму длинного ответа на каждый токен](series/A0008-tui-fine-text-append.md) |
| A0009 | [Виртуализировать вложенные группы по реальной видимости](series/A0009-tui-virtualized-expanded-group.md) |
| A0010 | [Не разбирать дважды один проверенный SSE-фрагмент](series/A0010-tui-verified-delta-offsets.md) |
| A0011 | [Плоские виртуальные display units внутри больших сообщений](series/A0011-android-display-units.md) |
| A0012 | [Отделить изменения chrome/status от транскрипта](series/A0012-android-apply-impact.md) |
| A0013 | [Не сдвигать всю историю при добавлении страницы](series/A0013-android-segmented-archive.md) |
| A0014 | [Не создавать ContextChunk там, где нужен только поисковый результат](series/A0014-rg-narrow-hit.md) |
| A0015 | [Объединить подсчёт закодированного размера и сериализацию](series/A0015-file-encoded-sink.md) |
| A0016 | [Хешировать артефакт одновременно с упаковкой](series/A0016-single-pass-package-archive.md) |
| A0017 | [Готовить diff только при реальном монтировании](series/A0017-desktop-demand-diff.md) |
