# Как переносить патчи аудита связности

Патчи в `ready/` проверены каждый на указанной базе. Это не один проверенный стек из всех патчей и не подтверждение, что они уже в исходных репозиториях. `candidates/`, отчёты и альтернативы из `diagnostics/` не добавляются к счётчику. Перед переносом сверяйте ревизию в [индексе](README.md) и отчёте конкретной правки; проверяйте применимость в отдельной копии, до изменений в рабочей ветке.

## С чего начать

- Если список файлов тормозит из-за Git, начните с [#0474](ready/0474-extensions-files-refresh-while-git-pending.patch): список обновляется, не дожидаясь Git-пометок. Это проверено на процессе расширения, не в полном Desktop.
- Если список веток бывает неполным, [#0456](ready/0456-extensions-git-branch-inventory-truncated-display.patch) предупреждает в меню и поиске, если Core вернул неполный список. Дополнительные ветки не загружает.
- Если интересует память большого ответа истории, [#0398](ready/0398-core-encode-cold-http-history-from-pages.patch) убирает лишний буфер именно при кодировании HTTP-ответа. [Отчёт](reports/wave105-core-encode-cold-http-history.md) описывает границы синтетического замера; два теста возобновления падали также на исходной сборке.

## Зависимость, соседний патч и альтернатива — разные вещи

| Правка | Как применять |
| --- | --- |
| [#0467](ready/0467-extensions-quota-hide-metadata-only-badge.patch) | Сначала [#0194](ready/0194-extensions-quota-positive-remainder-label.patch): это обязательная зависимость. |
| [#0478](ready/0478-modules-anthropic-reuse-display-sanitize-buffer.patch) | Проверен отдельно и поверх #0376; #0376 не обязателен. |
| [#0479](ready/0479-modules-defer-sqlite-cache-rebind-copy.patch) | Для полного проверенного стека #0351 → #0363 → #0370 → #0385 → #0388 → #0394 → #0436 → #0454 используйте [вариант для серии](diagnostics/wave119-sqlite-rebind/over-previous-stack.patch) вместо основного. Произвольные подмножества этого стека не проверялись. |
| [#0482](ready/0482-modules-codex-catalog-project-visibility.patch) | Если уже применён #0177, используйте [вариант поверх #0177](diagnostics/wave120-codex-visibility-after-0177.patch) вместо основного. |

| [#0488](ready/0488-modules-compare-resident-fingerprint-without-string.patch) | Один файл применяется отдельно и поверх указанного полного стека с адаптированным #0479. #0479 не обязателен. |
| [#0501](ready/0501-desktop-release-gate-pin-extension-source.patch) | Для чистого Desktop основной файл; на проверенном стеке #0321 → #0322 → #0324 → #0365 → #0449 используйте [вариант для серии](diagnostics/wave123-release-extension-pin-over-stack.patch) вместо него. Проверка с двумя checkout подтверждает выбор источника, не полный релиз. |

Для остальных сочетаний смотрите указания у соответствующего патча. Снижение аллокаций в отдельных путях не складывается в прогноз ОЗУ, задержки запуска или FPS всей программы.

## Проверенная связка: виджет Model

Для Extensions `35aa975a`: **#0883 → #0884 → #0890 → #0900 → #0906 → #0908 → #0916 → [вариант #0951 после #0890](diagnostics/w200-effort-index-after-0890.patch)**. Не применяйте основной #0951 одновременно с вариантом; #0883 идёт до #0916. [Результаты совместной проверки SDK, Model и протокола](reports/model-widget-bundle-35aa975a.md). Это не полная сборка Desktop.

Для подписи значка после этой связки используйте [вариант #0979 после #0906](diagnostics/w204-model-label-after-0906.patch), а не основной #0979. На полном порядке выше сравнил восемь правок с девятью: 30/30 тестов Model на обеих сторонах и 254 побайтно одинаковых протокольных сообщения в 104 сценариях. Это проверка расширения, не окна и не провайдера. [Отчёт о сочетании](reports/model-widget-bundle-nine-35aa975a.md).

Для сгруппированного списка затем использовать [вариант #0985 для серии](diagnostics/w205-model-route-after-0883.patch), а не основной #0985. На чистом дереве и поверх девяти правок совпали выводы 120 пар нативных сценариев; подробности в [отчёте #0985](reports/w205-extensions-pass-model-route-selection-to-picker.md).

Для окна усилий при переключении модели #0991 применялся тем же основным файлом как отдельно, так и после полной предыдущей серии Model (с вариантами #0951, #0979 и #0985 по ссылкам выше). [Нативные проверки #0991](reports/w206-extensions-own-pending-effort-preview-in-catalog.md).

Для активной модели #0997 (единый источник усилия для бейджа и шагов) применялся тем же основным файлом как отдельно, так и после указанной серии с #0991. [Результаты #0997](reports/w207-extensions-share-active-model-effort-source.md).

Для переноса #1009 поверх #0997 используйте [вариант #1009 после #0997](diagnostics/w209-model-effort-id-after-0997.patch), а при одновременном #0882 — [вариант с #0882](diagnostics/w209-model-effort-id-after-0997-with-0882.patch). Только один из трёх файлов #1009. [Проверки #1009](reports/w209-extensions-carry-admitted-effort-id.md).

## Проверенная связка: Usage

Для Extensions `35aa975a`: **#0902 → #0924 → #0940 → [вариант #0984 после #0924](diagnostics/w205-usage-mode-after-0924.patch)**. Это альтернатива основному #0984. [Проверки значка и опроса](reports/w205-extensions-use-one-usage-badge-display-mode.md).

## Проверенная связка: кэш Codex

Для Modules `da7b5949`: **#0879 → [вариант #0982 после #0879](diagnostics/w207-codex-metadata-after-0879.patch)**. Не добавляйте основной #0982 поверх варианта. Каталог освобождает просроченную запись до запроса, квота сохраняет прежнее правило. [Проверки ошибки, отмены и параллельного чтения](reports/w207-codex-metadata-stack.md).

## Проверенные сочетания: Context Pack и Mode

- Для Modules `da7b5949` поверх #0919 использовать [вариант #1000](diagnostics/w208-context-task-after-0919.patch) вместо основного патча. [Проверки построителей контекста](reports/w208-modules-narrow-context-builder-input-to-task.md).
- Для Extensions `35aa975a` поверх #0931 использовать [вариант #1003](diagnostics/w208-mode-selector-after-0931.patch), а не основной #1003. Допустимые значения по-прежнему проверяет объявленный контрол. [Проверки селектора Mode](reports/w208-extensions-own-mode-action-description.md).

## Сочетания W211

- **#1017** для чистого Desktop или [вариант поверх сборочной серии](diagnostics/w211-source-checkout-after-1011.patch), где уже есть #0903, #1004 и #1011. Вариант сохраняет оба существующих импорта. [Отчёт #1017](reports/w211-desktop-share-pinned-source-checkout-path.md).
- **#1020** для чистых Extensions или [вариант поверх серии Files](diagnostics/w211-files-truncation-after-0961.patch). [Порядок применения и проверки #1020](reports/w211-extensions-return-files-truncation-with-read-result.md).
- **#1021 требует SDK из #0906**. Для чистой базы сначала #0906, затем основной #1021. Если уже применена полная сочетанная серия Mode, Context, Quota и TPS, используйте [вариант для серии](diagnostics/w211-lazy-preview-badge-after-series.patch) вместо основного. [Точный порядок и тесты #1021](reports/w211-extensions-use-sdk-lazy-preview-badge.md).

Для проверки отладочных файлов **#1023** используется основной файл на чистом Desktop либо [вариант после #1017](diagnostics/w212-release-symbols-after-1017.patch) на проверенной сборочной серии W189–211. [Проверки реальных ELF и CLI](reports/w212-desktop-own-debug-file-validation-in-symbols.md).

## Сочетания W213

- **#1029** на чистом Desktop либо [вариант после сборочной серии W189–212](diagnostics/w213-extension-source-path-after-w212.patch).
- **#1032** на чистых Extensions либо [вариант после #0930, #0966 и #1002](diagnostics/w213-markdown-prose-key-after-0966.patch).
- **#1033** на чистых Extensions (также проверен после одиночного #1027) либо [вариант для полной серии Model до #1009 и #1027](diagnostics/w213-model-menu-source-after-series.patch), включая вариант серии с #0882.

Каждый вариант заменяет основной файл, а не применяется поверх него. [Проверки W213](reports/w213.md).

## Сочетания W214

- **#1035**: на чистом Desktop основной файл; на сборочной серии W189–213, включая #0887 и варианты #1017/#1023/#1029, [вариант для серии](diagnostics/w214-release-component-roots-after-w213.patch).
- **#1039**: на чистых Extensions и после одиночного #1033 основной файл; на полной серии Model с #0890, #1027 и вариантом #1033, включая сочетание с #0882, [вариант для серии](diagnostics/w214-model-preview-render-owner-after-series.patch).

Альтернативы применяются **вместо** основных файлов. [Проверки W214](reports/w214.md).

## Сочетания W215

- **#1040**: после #0954 использовать [вариант для серии](diagnostics/w215-settings-scroll-page-id-after-0954.patch).
- **#1041**: на сборочной серии W189–214 с #1035 использовать [вариант для серии](diagnostics/w215-release-transaction-after-w214.patch).
- **#1045**: на полной серии Model через W214 использовать [вариант для серии](diagnostics/w215-model-effort-fallback-after-series.patch).

Все варианты заменяют основной файл. [Проверки W215](reports/w215.md).

## Сочетания W216

- **#1049**: на серии Plan после #0911 и #0977 использовать [вариант для серии](diagnostics/w216-plan-view-lifetime-after-0977.patch).
- **#1050**: на серии Model через #1045, в том числе с #0882, использовать [вариант для серии](diagnostics/w216-effort-stepper-after-series.patch).

Варианты заменяют основные файлы. [Проверки W216](reports/w216.md).

## Сочетания W217

- **#1051**: на чистых исходниках Desktop основной файл. На сборочной серии W189–215 с вариантами #1035 и #1041 использовать [вариант для серии](diagnostics/w217-portable-symbol-env-after-w215.patch). Порядок указан в отчёте #1051.
- **#1056**: на полной серии Model через #1050, в том числе с #0882, использовать [вариант для серии](diagnostics/w217-model-effort-choice-summary-after-series.patch).

Альтернативы заменяют основные файлы. [Проверки W217](reports/w217.md).
