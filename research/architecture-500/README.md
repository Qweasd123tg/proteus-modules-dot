# Proteus DOT — 500 architectural research sketches

Goal: make Proteus lighter, faster and simpler by removing whole unnecessary stages and recurring work, while preserving modularity, safe Rust, compatibility and exact behavior. BamboUI and FTLC are inspiration, not migration targets. The supplied x86-64 rewrite screenshot is anecdotal, not an equivalent benchmark.

Independent A-series; not counted as accepted DOT production patches. Every sketch includes actual source revision, paths, current cause, minimum work, design/pseudocode, equivalence and A/B proposal, permission boundary. Status changes to tested only with actual evidence. Cross-owner contract/vendor/Forge changes require explicit prior agreement. No product app branch pushes.

Published sketches: A0001–A0076. Next research cycle starts A0077. The diagnostic companion for A0001 is a smoke-tested measurement helper, not GPU evidence.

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
| A0044 | [Принимать последовательность PTY-данных одним обновлением](series/A0044-tui-pty-batch-admission.md) |
| A0045 | [Один запрос списка терминалов на поколение сессии](series/A0045-tui-terminal-list-admission.md) |
| A0046 | [Ранжировать автодополнение до создания тяжёлых действий](series/A0046-tui-rank-borrowed-actions.md) |
| A0047 | [Разделить статическую регистрацию команд и живые условия](series/A0047-tui-keymap-static-descriptors.md) |
| A0048 | [Не декодировать одинаковые неизменяемые миниатюры параллельно](series/A0048-tui-inflight-thumbnail-sharing.md) |
| A0049 | [Объединять идентичные незавершённые запросы вывода shell](series/A0049-tui-shell-poll-broker.md) |
| A0050 | [Обход шрифтовых диапазонов одним монотонным курсором](series/A0050-font-run-cursor.md) |
| A0051 | [Единая классификация grapheme для fallback и emoji](series/A0051-font-grapheme-classification.md) |
| A0052 | [Стабильные параметры шрифта хранить рядом с LoadedFont](series/A0052-font-loaded-match-record.md) |
| A0053 | [Ограничить временное владение растровым глифом точным запросом](series/A0053-glyph-raster-lifetime-ticket.md) |
| A0054 | [Отменять устаревшие таймеры повторного кадра](series/A0054-wayland-retry-deadlines.md) |
| A0055 | [Развязать готовность драйверов и первого доступного окна](series/A0055-mixed-driver-startup.md) |
| A0056 | [Один приём каталога Core для окон общей связи](series/A0056-desktop-shared-catalog-admission.md) |
| A0057 | [Топология вкладок отдельно от временной геометрии перетаскивания](series/A0057-retained-split-geometry.md) |
| A0058 | [Вывести единственную проверенную регистрацию пакетов из первого кадра](series/A0058-validated-extension-prewarm.md) |
| A0059 | [Не создавать SessionChanged для нулевого числа законных получателей](series/A0059-subscriber-aware-projection.md) |
| A0060 | [Принять уже начатую подгрузку истории вместо повторного запроса](series/A0060-android-prefetch-promotion.md) |
| A0061 | [Не декодировать неизменную целую страницу просмотрщика дочерних чатов](series/A0061-android-unchanged-child-page.md) |
| A0062 | [Вложенный просмотрщик не должен создавать полноценный корневой Chat](series/A0062-android-child-reader-surface.md) |
| A0063 | [Компактное владение каталогом моделей и вариантов](series/A0063-android-columnar-choice-catalog.md) |
| A0064 | [Счётчик статуса папки вместо обхода её участников в кадре](series/A0064-android-folder-busy-summary.md) |
| A0065 | [Асинхронное владение потоками вместо блокирующих цепочек обёрток](series/A0065-android-async-stream-owner.md) |
| A0066 | [Компилировать буквальные пути один раз на запрос](series/A0066-rg-compiled-path-predicate.md) |
| A0067 | [Не проверять общих предков отсутствующих каталогов повторно](series/A0067-rg-root-ancestry-plan.md) |
| A0068 | [Выбранный навык без удержания всех метаданных каталога](series/A0068-skill-selected-projection.md) |
| A0069 | [Валидировать неиспользуемые YAML поля без материализации значений](series/A0069-skill-yaml-validation-only.md) |
| A0070 | [Общий проверяемый жизненный цикл дочерних процессов](series/A0070-bounded-child-lifecycle.md) |
| A0071 | [Будить SDK по завершении HTTP, а не каждые 40 мс](series/A0071-extension-http-completion-wake.md) |
| A0072 | [Не удерживать очередь распарсенных JSON DOM](series/A0072-extension-defer-inbox-decode.md) |
| A0073 | [Не читать latest_tool_state, когда полнота последнего Plan уже доказана](series/A0073-plan-authoritative-head-certificate.md) |
| A0074 | [Стабильный индекс порядка каталога моделей при смене выбора](series/A0074-extension-model-catalog-order-index.md) |
| A0075 | [Распространить заимствованную проекцию таблиц на вложенное дерево](series/A0075-nested-borrowed-json-tables.md) |
| A0076 | [Вычислить viewport сложного SVG при единственном авторитетном разборе](series/A0076-svg-viewport-single-parse.md) |

[Численный потенциал A0001–A0076](potential.md) — расчётные оценки отдельно от измеренных патчей; значения добавлены также к каждому эскизу. Последнее направление: реальные проверенные Rust .patch, этот A-реестр только очередь исследования.
