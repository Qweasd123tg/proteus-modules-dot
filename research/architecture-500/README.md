# Proteus DOT — 500 architectural research sketches

Goal: make Proteus lighter, faster and simpler by removing whole unnecessary stages and recurring work, while preserving modularity, safe Rust, compatibility and exact behavior. BamboUI and FTLC are inspiration, not migration targets. The supplied x86-64 rewrite screenshot is anecdotal, not an equivalent benchmark.

Independent A-series; not counted as accepted DOT production patches. Every sketch includes actual source revision, paths, current cause, minimum work, design/pseudocode, equivalence and A/B proposal, permission boundary. Status changes to tested only with actual evidence. Cross-owner contract/vendor/Forge changes require explicit prior agreement. No product app branch pushes.

Published sketches: A0001–A0043. Next research cycle starts A0044. The diagnostic companion for A0001 is a smoke-tested measurement helper, not GPU evidence.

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
| A0018 | [Поколение структуры вместо глобальной ревизии проекции](series/A0018-tui-projection-generation.md) |
| A0019 | [Один ABI Changed на все потребители одного flush](series/A0019-tui-single-plugin-bridge.md) |
| A0020 | [Одна классификация медиа на весь ответ](series/A0020-tui-shared-reply-media-index.md) |
| A0021 | [Дерево счётчиков поиска по частям вместо пересмотра всех строк](series/A0021-tui-incremental-find-counts.md) |
| A0022 | [Начальный атлас по занятой площади, а не фиксированный большой лист](series/A0022-gpu-adaptive-atlas.md) |
| A0023 | [Не пробовать все заведомо непригодные листы атласа](series/A0023-gpu-atlas-candidate-index.md) |
| A0024 | [Пакетная загрузка новых глифов вместо мелких GPU операций](series/A0024-gpu-batched-glyph-transfer.md) |
| A0025 | [Не удерживать рабочую арену исключительной большой сцены](series/A0025-gpu-scene-scratch-retirement.md) |
| A0026 | [Отложить построение скрытого транскрипта при непрозрачной панели](series/A0026-android-hidden-presentation-debt.md) |
| A0027 | [Стабильные сущности области ввода, заголовка и истории](series/A0027-android-retained-compositing-lanes.md) |
| A0028 | [Событийно освобождать закрытые детали инструмента](series/A0028-android-detail-lifecycle.md) |
| A0029 | [Один сигнал подгрузки на изменение спроса области видимости](series/A0029-android-viewport-demand.md) |
| A0030 | [Потоковый архивный поиск без удержания целого блока](series/A0030-archive-bounded-stream.md) |
| A0031 | [Читать несколько сырых файлов сразу в конечный выходной буфер](series/A0031-raw-batched-read-output.md) |
| A0032 | [Чтение всего файла и подсчёт строк в одной стадии](series/A0032-full-file-read-sink.md) |
| A0033 | [Не собирать промежуточный stdout+stderr перед ответом](series/A0033-git-fragment-output.md) |
| A0034 | [Не держать всё заведомо неверное описание навыка](series/A0034-skill-invalid-header-drain.md) |
| A0035 | [Одна проекция дочерних агентов на родительский чат](series/A0035-parent-child-binding-projection.md) |
| A0036 | [Переиспользовать неизменный мобильный хвост при смене метаданных](series/A0036-desktop-mobile-tail-projection.md) |
| A0037 | [Топология боковой панели не должна пересобираться при каждом paint](series/A0037-desktop-sidebar-topology.md) |
| A0038 | [Проецировать необходимые поля состояния до сериализации](series/A0038-extension-state-projection-before-wire.md) |
| A0039 | [Разреженное представление инструментальных строк по абсолютному индексу](series/A0039-extension-sparse-tool-entry-view.md) |
| A0040 | [Не вызывать callback расширения при неизменных входах](series/A0040-extension-render-dependency-scheduler.md) |
| A0041 | [Одна Git-операция для совпадающих параллельных запросов](series/A0041-concurrent-git-observation.md) |
| A0042 | [Инкрементальный фронтир графа Git с диапазонами рёбер](series/A0042-git-persistent-frontier.md) |
| A0043 | [Разделить перечитывание директорий и построение видимого дерева](series/A0043-files-retained-visible-layout.md) |
