Warning: truncated output (original token count: 28181)
Total output lines: 1199

Warning: truncated output (original token count: 28160)
Total output lines: 1194

Warning: truncated output (original token count: 28186)
Total output lines: 1190

Warning: truncated output (original token count: 28150)
Total output lines: 1186

Warning: truncated output (original token count: 28133)
Total output lines: 1176

Warning: truncated output (original token count: 28212)
Total output lines: 1173

Warning: truncated output (original token count: 28172)
Total output lines: 1168

Warning: truncated output (original token count: 28204)
Total output lines: 1168

Warning: truncated output (original token count: 28279)
Total output lines: 1171

Warning: truncated output (original token count: 28197)
Total output lines: 1169

Warning: truncated output (original token count: 28207)
Total output lines: 1164

Warning: truncated output (original token count: 28158)
Total output lines: 1158

Warning: truncated output (original token count: 28160)
Total output lines: 1155

Warning: truncated output (original token count: 28174)
Total output lines: 1154

Warning: truncated output (original token count: 28171)
Total output lines: 1152

Warning: truncated output (original token count: 28164)
Total output lines: 1147

Warning: truncated output (original token count: 28147)
Total output lines: 1138

Warning: truncated output (original token count: 28212)
Total output lines: 1134

Warning: truncated output (original token count: 28182)
Total output lines: 1138

Warning: truncated output (original token count: 28122)
Total output lines: 1128

Warning: truncated output (original token count: 28083)
Total output lines: 1123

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

## Сочетания W218

- **#1058**: на накопленной сборочной серии после #1051 использовать [вариант для серии](diagnostics/w218-portable-manifest-owner-after-1051.patch).
- **#1062**: на полной серии Model через #1056, в том числе с #0882, использовать [вариант для серии](diagnostics/w218-model-popup-navigation-after-series.patch).

На чистой базе действуют основные файлы. Варианты не накладываются поверх основных. [Проверки W218](reports/w218.md).

## Сочетания W219

- **#1067**: на серии Usage #0902 → #0924 → #0940 → вариант #0984 использовать [вариант для серии](diagnostics/w219-usage-cache-ratio-after-0984.patch).
- **#1068**: на полной серии Model через #1062, также с #0882, использовать [вариант для серии](diagnostics/w219-model-command-after-series.patch).

Альтернативы заменяют основные файлы. [Проверки W219](reports/w219.md).

## Сочетания W220

- **#1071**: после #1042 использовать [вариант для серии](diagnostics/w220-mode-catalog-after-1042.patch).
- **#1073**: на серии Context #0888 + #1008 использовать [вариант для серии](diagnostics/w220-context-layout-total-after-1008.patch).
- **#1074 требует #1033.** На чистых Extensions сначала основной #1033, затем основной #1074. На полной серии Model через #1068, включая сочетание с #0882, используйте [вариант для серии](diagnostics/w220-model-menu-availability-after-series.patch) вместо основного #1074.

Варианты не накладываются поверх основных. [Проверки W220](reports/w220.md).

## Сочетания W221

- **#1076**: на сборочной серии через #1070 использовать [вариант для серии](diagnostics/w221-portable-smoke-python-after-1070.patch).
- **#1077**: после #0941 использовать [вариант для серии](diagnostics/w221-acp-delta-after-0941.patch).
- **#1080**: на полной серии Model через #1074, включая сочетание с #0882, использовать [вариант для серии](diagnostics/w221-minimum-effort-selection-after-series.patch).

На чистых базах применяются основные файлы. Диагностические варианты их заменяют. [Проверки W221](reports/w221.md).

## Сочетания W222

- **#1085**: на полной серии Model через #1080, включая сочетание с #0882, использовать [вариант для серии](diagnostics/w222-model-selection-pending-after-series.patch).
- **#1086**: на сборочной серии через #1076 использовать [вариант для серии](diagnostics/w222-forge-bundle-name-after-1076.patch).

На чистых базах применяются основные файлы. Варианты заменяют, а не дополняют основные. [Проверки W222](reports/w222.md).

## Сочетания W223

- **#1088**: на сборочной серии через #1086 использовать [вариант для серии](diagnostics/w223-portable-pin-snapshot-after-1086.patch).
- **#1092**: на полной серии Model через #1085, в том числе с #0882, использовать [вариант для серии](diagnostics/w223-model-view-state-after-series.patch).

На чистых базах применяются основные файлы. Варианты заменяют основные. [Проверки W223](reports/w223.md).

## Сочетания W224

- **#1097**: после #0996, #1020, #1026 и #1055 использовать [вариант Files для серии](diagnostics/w224-files-folder-expansion-after-1055.patch).
- **#1098**: на полной серии Model через #1092, включая сочетание с #0882, использовать [вариант для серии](diagnostics/w224-model-badge-label-after-series.patch).

На чистой базе применяются основные файлы. Варианты заменяют основные. [Проверки W224](reports/w224.md).

## Сочетания W225

- **#1100**: на сборочной серии через #1094 использовать [вариант для серии](diagnostics/w225-release-bind-validated-heads-after-1094.patch) вместо основного. Правка относится к `release.py assets`; не меняет правило поздней проверки пинов в Portable и не расширяет #1088 до утверждения о публикации Portable при смене пина.

[Проверки W225](reports/w225.md).

## Сочетания W226

- **#1106**: на сборочной серии через #1100 использовать [вариант для серии](diagnostics/w226-cargo-test-neutral-options-after-1100.patch).
- **#1109**: для Mode после #0931, варианта #1003 после #0931 и #1021 с SDK #0906 использовать [вариант для серии](diagnostics/w226-mode-preview-catalog-after-1021.patch).

На чистой базе применяются основные файлы. Вариант применяется вместо основного. [Проверки W226](reports/w226.md).

## Сочетания W227

- **#1110**: на чистой базе использовать основной файл; на серии Model через #1104 использовать [вариант для серии](diagnostics/w227-reasoning-projection-after-1104.patch), а с дополнительным #0882 только [вариант с #0882](diagnostics/w227-reasoning-projection-after-1104-with-0882.patch). Эти три файла взаимоисключающие.

[Проверки W227](reports/w227.md).

## Сочетания W228

- **#1117**: для сборочной серии через #1112 использовать [вариант для серии](diagnostics/w228-vendor-lock-snapshot-after-1112.patch).
- **#1118**: после #0895 использовать [вариант для серии](diagnostics/w228-borrow-profile-model-after-0895.patch).
- **#1121**: на полной серии Model через #1110, со сгруппированным маршрутом #0985 и с #0882 или без него, использовать [вариант для серии](diagnostics/w228-catalog-route-dedupe-after-series.patch).

Варианты применяются вместо основных файлов. [Проверки W228](reports/w228.md).

## Сочетания W229

- **#1123**: на сборочной серии через #1117 использовать [вариант для серии](diagnostics/w229-portable-full-without-base-after-1117.patch). Вариант также обновляет фикстуру `PortableSelectionTests` после #1088.
- **#1125**: после #1012 использовать [вариант для серии](diagnostics/w229-responses-identity-after-1012.patch).
- **#1126**: на серии Git через #1091 использовать [вариант для серии](diagnostics/w229-git-amend-draft-after-1091.patch).
- **#1127**: на полной серии Model через #1121, в том числе с #0882, использовать [вариант для серии](diagnostics/w229-legacy-model-options-after-series.patch).

Варианты заменяют основные файлы. [Проверки W229](reports/w229.md).

## Сочетания W230

- **#1132**: для TPS через #0896, #0958, #1021 (вариант для серии), #1038 и SDK #0906 использовать [вариант для серии](diagnostics/w230-tps-session-path-after-1038.patch).
- **#1133**: для серии Model через #1127, с #0882 или без него, использовать [вариант для серии](diagnostics/w230-model-placeholder-after-series.patch).

На чистой ревизии Extensions с одним отдельно применённым #1127 для основного #1133 проверен `git apply -C1`; для полной серии использовать вариант выше.

Варианты заменяют основные файлы. [Проверки W230](reports/w230.md).

## Сочетания W231

- **#1138**: на серии Plan через #0911, #0977, #1049 (вариант после #0977) и #1084 использовать [вариант для серии](diagnostics/w231-plan-retry-owned-by-error-after-1084.patch).
- **#1139**: для серии Model через #1133, с #0882 или без него, использовать [вариант для серии](diagnostics/w231-model-badge-source-after-series.patch).

Варианты заменяют основные файлы. [Проверки W231](reports/w231.md).

## Сочетания W232

- **#1145**: для серии Model через #1139, с #0882 или без него, использовать [вариант для серии](diagnostics/w232-typed-model-popup-pages-after-series.patch) вместо основного файла.

[Проверки W232](reports/w232.md).

## Сочетания W233

- **#1147**: на проверенной Build-серии через #1141 использовать [вариант для серии](diagnostics/w233-smoke-validated-version-after-1141.patch).
- **#1150**: на Context после #0888, #1008 и #1073 (вариант для серии) использовать [вариант для серии](diagnostics/w233-context-estimate-provenance-after-1073.patch).
- **#1151**: на Model через #1145, с #0882 или без него, использовать [вариант для серии](diagnostics/w233-model-missing-catalog-entry-after-series.patch).

Варианты заменяют основные файлы. [Проверки W233](reports/w233.md).

## Сочетания W234

- **#1156**: на Git-серии через #1126 (вариант после #1091) использовать [вариант для серии](diagnostics/w234-git-tab-view-rebind-after-1126.patch).
- **#1157**: на Model через #1151, с #0882 или без него, использовать [вариант для серии](diagnostics/w234-model-effort-stepper-after-series.patch).

Варианты заменяют основные файлы. [Проверки W234](reports/w234.md).

## Сочетания W235

- **#1159**: на сборочной серии через #1153 использовать [вариант для серии](diagnostics/w235-portable-empty-extension-source-after-1153.patch).
- **#1160**: после #1136 использовать [вариант для серии](diagnostics/w235-toml-value-decoration-after-1136.patch).
- **#1163**: после одного #1068 или на Model через #1157, с #0882 или без него, использовать [вариант для серии](diagnostics/w235-model-selector-once-after-series.patch).

Варианты заменяют основные файлы. [Проверки W235](reports/w235.md).

## Сочетания W236

- **#1165**: для сборочной серии через #1159 использовать [вариант для серии](diagnostics/w236-vendor-cargo-package-after-1159.patch).
- **#1168**: на Plan через #1138 (вариант после #1084) использовать [вариант для серии](diagnostics/w236-plan-cache-session-address-after-1138.patch).
- **#1169**: на Model через #1163, с #0882 или без него, использовать [вариант для серии](diagnostics/w236-model-preview-boundary-after-series.patch).

Варианты заменяют основные файлы. [Проверки W236](reports/w236.md).

## Сочетания W237

- **#1173**: на Plan через #1168 (вариант после #1138) использовать [вариант для серии](diagnostics/w237-plan-mounted-snapshot-after-1168.patch).
- **#1174**: на Model через #1169, с #0882 или без него, использовать [вариант для серии](diagnostics/w237-typed-extra-selects-after-series.patch).

Варианты заменяют основные файлы. [Проверки W237](reports/w237.md).

Отдельный Build-кандидат исключён как дубль #0999. Дополнительная проверка именно #0999 через реальный Portable CLI с 131 синтетическим модулем сохранила создание и повторное открытие обоих тестовых хранилищ; три отрицательных сценария не заменили прошлый пакет. Core был инертным имитатором; это не проверка живого приложения.

## Сочетания W238

- **#1176**: на сборочной серии через #1165 использовать [вариант для серии](diagnostics/w238-vendor-manifest-example-after-1165.patch).
- **#1179**: на Usage через #0902, #0924, #0984 (вариант после #0924), #1067 (вариант после #0984) использовать [вариант для серии](diagnostics/w238-usage-totals-after-1067.patch).
- **#1180**: для Model через #1174 использовать [вариант для серии без #0882](diagnostics/w238-model-effort-selection-after-series.patch) либо [с #0882](diagnostics/w238-model-effort-selection-after-series-with-0882.patch).

Варианты заменяют основные файлы. [Проверки W238](reports/w238.md).

## Сочетания W239

- **#1181**: основной файл требует #1111. На чистой базе вместо него использовать [составной вариант, уже содержащий #1111](diagnostics/w239-retained-tree-target-standalone-with-1111.patch), не накладывая #1111 отдельно. Деревья этих двух маршрутов совпали.
- **#1183**: после #1118 использовать [вариант для серии](diagnostics/w239-owned-model-edit-after-1118.patch).
- **#1185**: на Git через #1156 (вариант после #1126) использовать [вариант для серии](diagnostics/w239-git-pagination-after-1156.patch).
- **#1186**: на Model через #1180, с #0882 или без него, использовать [вариант для серии](diagnostics/w239-shared-model-preview-selection-after-series.patch).

Варианты заменяют основные файлы. [Проверки W239](reports/w239.md).

## Сочетания W240

- **#1191**: на Files после #0996, #1020, #1026, #1055, #1097 и #1120 использовать [вариант для серии](diagnostics/w240-files-scope-expand-after-1120.patch).
- **#1192**: на Model через #1186, с #0882 или без него, использовать [вариант для серии](diagnostics/w240-model-action-target-before-view-after-series.patch).

Варианты заменяют основные файлы. [Проверки W240](reports/w240.md).

## Сочетания W241

- **#1194**: для базы установщика с #0881 использовать [вариант после #0881](diagnostics/w241-launcher-exec-tryexec-after-0881.patch).
- **#1197**: для Quota через #1115 использовать [вариант для серии](diagnostics/w241-quota-session-owner-after-1115.patch).
- **#1198**: на Model через #1192, с #0882 или без него, использовать [вариант для серии](diagnostics/w241-model-pending-controls-after-series.patch).

Варианты заменяют основные файлы. [Проверки W241](reports/w241.md).

## Сочетания W242

- **#1203**: на Git до #1185 проверен [вариант для серии](diagnostics/w242-git-graph-query-after-1185.patch). Основной патч здесь даёт те же файлы, брать только одну форму.
- **#1204**: на Model через #1198, с #0882 или без него, использовать [вариант для серии](diagnostics/w242-model-read-only-fallback-after-series.patch) вместо основного файла.

[Проверки W242](reports/w242.md).

## Сочетания W243

- **#1206**: на сборочной серии через #1176 использовать [вариант для серии](diagnostics/w243-vendor-relative-targets-after-1176.patch).
- **#1209**: на Context через #1150 (вариант после #1073) использовать [вариант для серии](diagnostics/w243-context-compact-usage-after-1150.patch).
- **#1210**: на Model через #1204, с #0882 или без него, использовать [вариант для серии](diagnostics/w243-legacy-picker-snapshot-after-series.patch).

Варианты заменяют основные файлы. [Проверки W243](reports/w243.md).

## Сочетания W244

- **#1212**: на сборочной серии через #1206 использовать [вариант для серии](diagnostics/w244-jsonl-record-boundaries-after-1206.patch).
- **#1215**: на Plan и SDK через #1173 использовать [вариант для серии](diagnostics/w244-plan-current-entries-after-1173.patch).
- **#1216**: на Model через #1210 использовать [вариант без #0882](diagnostics/w244-model-effort-caption-after-series.patch) или [вариант с #0882](diagnostics/w244-model-effort-caption-after-series-with-0882.patch).

Варианты заменяют основные файлы. [Проверки W244](reports/w244.md).

## Сочетания W245

- **#1217**: основной файл требует #0992. На чистой базе вместо него использовать [составной вариант с #0992](diagnostics/w245-inline-widget-cache-standalone-with-0992.patch), не накладывая #0992 отдельно.
- **#1218**: на сборочной серии через #1212 использовать [вариант для серии](diagnostics/w245-portable-executable-inventory-after-1212.patch).
- **#1221**: на Files через #1191 (вариант после #1120) использовать [вариант для серии](diagnostics/w245-files-created-document-owning-view-after-1191.patch).
- **#1222**: на Model через #1216, с #0882 или без него, использовать [вариант для серии](diagnostics/w245-model-fallback-availability-after-series.patch).

Варианты заменяют основные файлы. [Проверки W245](reports/w245.md).

## Сочетания W246

- **#1227**: на Git через #1203 применять [вариант для серии](diagnostics/w246-git-branch-control-after-1203.patch).
- **#1228**: на Model через #1222, с #0882 или без него, применять [вариант для серии](diagnostics/w246-model-declared-extra-id-after-series.patch).

Варианты заменяют основные файлы. [Проверки W246](reports/w246.md).

## Сочетания W247

- **#1229**: основной файл требует #1022. На исходном Desktop без #1022 использовать [самостоятельный вариант](diagnostics/w247-child-chat-visibility-standalone.patch), который не включает #1022.
- **#1230**: на сборочной серии через #1224 применять [вариант для серии](diagnostics/w247-smoke-ready-deadline-after-1224.patch).
- **#1232**: после #1000 применять [вариант для серии](diagnostics/w247-environment-mode-after-1000.patch).
- **#1234**: на Model через #1228, с #0882 или без него, применять [вариант для серии](diagnostics/w247-legacy-model-active-provider-after-series.patch).

Варианты заменяют основные файлы. [Проверки W247](reports/w247.md).

## Сочетания W248

- **#1238**: на Codex после #0982 использовать [вариант для серии](diagnostics/w248-codex-catalog-decode-after-0982.patch); отдельно и после одного #0879 проверен основной файл.
- **#1239**: на TPS через #1132 (вариант после #1038) использовать [вариант для серии](diagnostics/w248-tps-one-deadline-after-1132.patch).
- **#1240**: на Model через #1234, с #0882 или без него, использовать [вариант для серии](diagnostics/w248-effort-stepper-control-after-series.patch).

Варианты заменяют основные файлы. [Проверки W248](reports/w248.md).

## Сочетания W249

- **#1242**: на сборочной серии с #1129 использовать [вариант после #1129](diagnostics/w249-export-incomplete-profile-after-1129.patch).
- **#1245**: на Files через #1221 использовать [вариант для серии](diagnostics/w249-files-preview-menu-after-1221.patch).
- **#1246**: на Model через #1240, с #0882 или без него, использовать [вариант для серии](diagnostics/w249-model-preserve-peer-picker-after-series.patch).

Варианты заменяют основные файлы. [Проверки W249](reports/w249.md).

## Сочетания W250

- **#1248**: после #1023 использовать [вариант для упаковки](diagnostics/w250-build-after-1023.patch).
- **#1251**: на Git-серии до #1227 включительно см. точный порядок в [отчёте патча](reports/w250-extension.md) и используйте [вариант для стека](diagnostics/w250-git-graph-selection-after-stack-through-1227.patch).
- **#1252**: на Model-серии с вариантом #1246, с #0882 или без, использовать [вариант для серии](diagnostics/w250-model-selection-and-options-after-series.patch).

Варианты заменяют основные файлы. [Проверки W250](reports/w250.md).

## Сочетания W251

- **#1257**: на Quota-серии до #1197 включительно применяйте [вариант для стека](diagnostics/w251-quota-age-reply-after-stack-through-1197.patch) вместо основного. Порядок указан в [отчёте](reports/w251-extensions-quota-age-reply-from-receipt.md).
- **#1258**: редактор модели относится к **Desktop**, не к расширению Model; основной патч применяется к чистой базе.

[Проверки W251](reports/w251.md).

## Сочетания W252

- **#1264**: после одного #0951 использовать [вариант после #0951](diagnostics/w252-model-preview-effort-after-0951.patch); на полной серии с #1252, с #0882 или без, использовать [вариант для серии](diagnostics/w252-model-preview-effort-after-series.patch). Формы заменяют основной файл.

[Проверки W252](reports/w252.md).

## Сочетания W253

- **Поправка к накопительной форме #1252**: после #1252 (с #1139) применять [уточнение поиска источника бейджа](diagnostics/w253-model-badge-after-1252-series.patch), можно до или после #1264; допустимы обе цепочки, с #0882 и без. На чистой базе и на standalone #1252 поправка не нужна. [Отдельный отчёт](reports/w253-model-1252-compatibility.md). Поправка не входит в счётчик.

[Проверки W253](reports/w253.md).

## Сочетания W254

- **#1274**: на Git-серии через #1251 использовать [вариант для серии](diagnostics/w254-git-changes-own-selection-after-stack-through-1251.patch); точный порядок в [отчёте](reports/w254-extensions-git-own-change-selection-per-panel.md).
- **#1275**: на Model-серии до #1264, с #0882 или без, использовать [вариант для серии](diagnostics/w254-model-ignore-badge-actions-after-series.patch). Подходит с поправкой W253 к #1252 и без неё.

Варианты заменяют основные файлы. [Проверки W254](reports/w254.md).

## Сочетания W255

- **#1277**: после #1230 использовать [вариант для Portable smoke](diagnostics/w255-build-log-tail-after-1230.patch).
- **#1279**: после #1018 использовать [вариант для recall](diagnostics/w255-modules-recall-projection-after-1018.patch).
- **#1281**: на Model-серии до #1275, включая поправку W253 к #1252, с #0882 или без, использовать [вариант для серии](diagnostics/w255-model-fallback-effort-owner-after-series.patch).

Варианты заменяют основные файлы. [Проверки W255](reports/w255.md).

## Сочетания W256

- **#1286**: на Markdown-серии через #1263 использовать [вариант для серии](diagnostics/w256-markdown-reference-refresh-after-stack-through-1263.patch); [точный порядок](reports/w256-extensions-markdown-refresh-only-reference-dependent-prose.md).
- **#1287**: на Model-серии через #1281 с поправкой W253 к #1252, с #0882 или без, использовать [вариант для серии](diagnostics/w256-model-legacy-route-owner-after-series.patch).

Варианты заменяют основные файлы. [Проверки W256](reports/w256.md).

## Сочетания W257

- **#1292 требует SDK из [#1215](ready/1215-extensions-plan-key-current-plan-to-mounted-entries.patch)**: на чистой базе сначала #1215, затем #1292. На Plan-серии через #1215 взять [вариант для серии](diagnostics/w257-plan-entry-digest-after-stack-through-1215.patch), а не основной. [Точная последовательность](reports/w257-extensions-plan-separate-entries-and-execution-keys.md).
- **#1293**: на проверенной Model-серии через #1287, с #0882 или без, использовать [вариант для серии](diagnostics/w257-model-demo-step-style-after-series.patch).

Варианты заменяют основные файлы. [Проверки W257](reports/w257.md).

## Сочетания W258

- **#1294**: после #1016 брать [вариант для каталога](diagnostics/w258-desktop-readme-owns-subscription-after-1016.patch).
- **#1296**: после #1290 брать [вариант для Core](diagnostics/w258-core-profile-path-after-1290.patch).
- **#1298**: на Files-серии через #1245 брать [вариант для серии](diagnostics/w258-files-preview-selection-after-stack-through-1245.patch); точный порядок в [отчёте](reports/w258-extensions-files-preview-own-selection-by-row.md).
- **#1299 только для накопленной Model-серии через #1293**. На чистые Extensions не ставить. Основной патч для серии без #0882; с #0882 брать [вариант для серии](diagnostics/w258-model-remove-stepper-forwarder-after-series-with-0882.patch). [Обе точные цепочки](reports/w258-extensions-model-remove-effort-stepper-forwarder-on-series.md).

Варианты заменяют основные файлы. [Проверки W258](reports/w258.md).

## Сочетания W259

- **#1302**: после #1219 использовать [вариант для Core](diagnostics/w259-core-inline-model-path-after-1219.patch).
- **#1304**: на Mermaid-серии после #0934 → #1103 использовать [вариант для серии](diagnostics/w259-mermaid-reply-channel-after-1103.patch).
- **#1305**: на Model-серии через #1299, с #0882 или без, использовать [вариант для серии](diagnostics/w259-model-distinct-provider-headings-after-series.patch).

Варианты заменяют основные файлы. [Проверки W259](reports/w259.md).

## Сочетания W260

- **#1307**: после #0999 брать [вариант для сборки](diagnostics/w260-build-storage-candidates-after-0999.patch).
- **#1308**: после #1160 брать [вариант для Core](diagnostics/w260-core-typed-mode-fields-after-1160.patch).
- **#1310 требует [#1215](ready/1215-extensions-plan-key-current-plan-to-mounted-entries.patch)**. На Plan-серии через #1292 вместо основного применять [вариант для серии](diagnostics/w260-plan-current-positions-after-stack-through-1292.patch). [Точный порядок](reports/w260-extensions-plan-remember-current-draft-and-accepted-positions.md).
- **#1311**: на Model-серии через #1305, с #0882 или без, использовать [вариант для серии](diagnostics/w260-model-reset-vanished-child-after-series.patch).

Варианты заменяют основные файлы. [Проверки W260](reports/w260.md).

## Сочетания W261: свежие исходные ветки

Desktop `73addb3d3049718f42b274647cd8fe285e473c46`, Core `1f2dd17e279212ecd23acd61732758c390b496b8`, Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`, Extensions `71eb9807fb749508747f69b13ad947db4edf323d`. Все шесть основных файлов проверены на этих ревизиях; не накладывайте старые серии поверх уже интегрированных изменений. #1317 применим и после отдельной накопительной формы #1311; она не обязательна. [Проверки W261](reports/w261.md).

## Сочетания W262

Все шесть основных файлов применяются к свежим ревизиям W261. Отдельных вариантов нет. #1323 также проверен после #1317 и после накопительной формы #1311 → #1317; они не являются предпосылками чистого варианта. [Проверки W262](reports/w262.md).

## Сочетания W263

Все основные файлы проверены на свежих ревизиях W261. Для #1329 отдельно проверено применение на Model со стеком #1311 → #1317 → #1323; это не обязательные зависимости. [Проверки W263](reports/w263.md).

## Сочетания W264

- **#1335**: без #1311 брать основной, включая стек #1317 → #1323 → #1329. После накопительной формы #1311, как с последующими тремя патчами, так и без них, брать [вариант после #1311](diagnostics/w264-model-extra-controls-after-1311.patch). Он заменяет основной.

[Проверки W264](reports/w264.md).

## Сочетания W265

- **Desktop** обновлён до `c86e89de7b8c809272407e3a64be9b0b689ed2f0`; #1336 и #1337 проверены на нём. Остальные три исходные ревизии совпадают с W261.
- **#1341**: после накопительной формы #1311 использовать [вариант после #1311](diagnostics/w265-model-preview-owner-after-1311.patch), в том числе на стеке через форму #1335 для #1311. Основной подходит без #1311.

[Проверки W265](reports/w265.md).

## Сочетания W266

Все основные патчи проверены на текущих ревизиях W261/W265. **#1347 относится к Modules**, процесс Pi, а не к пакету Model-виджета. [Проверки W266](reports/w266.md).

## Сочетания W267

- Desktop: [#1349](ready/1349-desktop-native-history-compare-workload-receipts.patch) требует [#1343](ready/1343-desktop-native-history-report-groups-at-whole-tree-memory-peak.patch), который добавляет анализатор. Остальные патчи W267 проверены самостоятельно на своих ревизиях; см. [отчёт W267](reports/w267.md).

## Сочетания W268

- [#1357](ready/1357-modules-decode-display-checkpoint-only-for-servable-stage.patch) проверен самостоятельно и после [#1351](ready/1351-modules-move-final-writer-history-into-display-checkpoint.patch).
- [#1358](ready/1358-extensions-sdk-replace-entire-history-window-buffer.patch) проверен самостоятельно и после #1346 → #1352. [Проверки W268](reports/w268.md).

## Сочетания W269

- [#1363](ready/1363-modules-consume-suspended-history-for-display-checkpoint.patch) требует [#1351](ready/1351-modules-move-final-writer-history-into-display-checkpoint.patch); стек `#1351 → #1357 → #1363` проверен.
- [#1361](ready/1361-core-history-scale-report-memory-by-idle-age.patch) проверен на чистой базе и после #1355. [#1365](ready/1365-modules-pi-load-editor-tools-only-for-tool-slot.patch) проверен самостоятельно и после #1347. [Проверки W269](reports/w269.md).

## Сочетания W270

- Core: [#1368](ready/1368-core-detach-only-child-prompt-and-cwd.patch) требует [#1362](ready/1362-core-release-detached-peer-recorder-after-session-bind.patch). [#1367](ready/1367-core-history-scale-fingerprint-measurement-sources.patch) проверен на чистой базе и после #1355 → #1361.
- Extensions: если уже применён #1352, используйте [вариант после #1352](diagnostics/w270-extensions-git-share-worktree-status-after-1352.patch) **вместо** [#1370](ready/1370-extensions-git-share-immutable-worktree-status-between-sdk-and-view.patch). [Проверки W270](reports/w270.md).

## Сочетания W271

- Шесть патчей самостоятельны на указанных ревизиях. [#1372](ready/1372-core-history-scale-verify-shared-canonical-message-blocks.patch) проверен и с #1355 → #1361 → #1367. Для поддерживаемых цепочек SQLite и SDK см. [проверки W271](reports/w271.md).

## Сочетания W272

- [#1380](ready/1380-modules-decode-canonical-history-without-retaining-raw-blocks.patch) проверен независимо и поверх #1351 → #1357 → #1363. [Проверки W272](reports/w272.md).

## Сочетания W273

- Три самостоятельных патча. [Числа реального A/B #1380](reports/w273-headless-codec-ab.md) и [результаты W273](reports/w273.md); лабораторные прототипы сериализации и наблюдение за квотой не входят в число патчей.

## Сочетания W274

- [#1387](ready/1387-core-contracts-release-proven-equivalent-raw-journal-origins.patch) лежит в контрактах Core: для влияния на JSONL требуется пересобрать сам воркер Modules с изменённой закреплённой ревизией контрактов. Базы проверены отдельно. [Проверки W274](reports/w274.md).

## Сочетания W275

- [#1391](ready/1391-core-history-scale-align-complete-pss-scans-with-traced-scopes.patch) требует #1378 и #1386. #1383 даёт дополнительные метки, но не обязателен для самого анализатора.
- Для Extensions с #1316 используйте [вариант после #1316](diagnostics/w275-extensions-usage-fold-request-rows-after-1316.patch) вместо [#1392](ready/1392-extensions-usage-fold-request-rows-without-whole-json-tree.patch). [Полный отчёт W275](reports/w275.md).

## Сочетания W276

- [#1394](ready/1394-core-history-scale-receipt-display-head-before-restart.patch) проверен самостоятельно и на стеке #1355 → #1361 → #1367 → #1372 → #1378 → #1386 → #1391. [Проверки W276](reports/w276.md).

## Сочетания W277

- [#1398](ready/1398-core-release-transcript-rows-before-usage-revision-check.patch) требует [#1314](ready/1314-core-filter-stale-history-page-before-copying-messages.patch). Остальные применяются самостоятельно на базах своих отчётов.
- Desktop проверен на `9b15dcc52eb2b99ae7720e26ad57788f4e3c9469`. [Проверки W277 и замеры дерева для нескольких чатов](reports/w277.md).

## Сочетания W278

- [#1403](ready/1403-modules-release-compared-prefix-before-reading-appended-history.patch) проверен отдельно и после #1399. Скрипт #1406 применяется самостоятельно; для проверки упакованных v21 fixtures нужен #1372. Остальные патчи самостоятельны на ревизиях в отчётах. [Проверки W278](reports/w278.md).

## Сочетания W279

- Оба патча самостоятельны на ревизиях отчётов. [Проверки и измерения W279](reports/w279.md).

## W280

- #1409 рассчитан на Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`, без обязательного патча в Modules. Нативный stdio A/B использовал закреплённые SDK/контракты с #1387; [границы проверок W280](reports/w280.md).

## W281

- #1410 уже предполагает актуальный Core `1f2dd17e279212ecd23acd61732758c390b496b8`, где стартовая часть #0366 присутствует; не накатывайте #0366 второй раз. #1411 рассчитан на Desktop `9b15dcc52eb2b99ae7720e26ad57788f4e3c9469`, заменяет непубликовавшийся W280-кандидат.
- #1412 применяется на чистый Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb` и после #1376. #1413 не пересекается с #1409; нативная проверка использует lock-pin с #1387. [Проверки W281](reports/w281.md).

## W282

- #1414 применяется на чистом Core `1f2dd17e279212ecd23acd61732758c390b496b8`. #1415 требует порядок Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb` → #1413 → #1415; …181 tokens truncated…еняет политику удаления и сохранения.
- [Подробности](reports/w309.md): каталог, Git и память ядра модели в этой пачке являются диагностикой, не изменением протоколов.

## W310

- #1493: Desktop `9b15dcc52eb2b99ae7720e26ad57788f4e3c9469`, отдельно и после #1484 на применение.
- #1494: Core `1f2dd17e279212ecd23acd61732758c390b496b8`. #1495: Extensions `71eb9807fb749508747f69b13ad947db4edf323d`. Оба сохраняют прежнее обращение в смешанных версиях; сокращение трафика при просмотре получаем только вместе.
- На стеке #1459 → #1430 брать [согласованный вариант](diagnostics/w310-git-inspector-after-1459-1430.patch) **вместо** базового #1495; проверен на применение и пакетные тесты, нативная матрица использует базовый вариант. Ограничение отдельного файла и [замеры](reports/w310.md).

## W311

- #1496: Extensions `71eb9807fb749508747f69b13ad947db4edf323d` строго **после #1495**.
- На стеке #1459 → #1430 → [альтернативный #1495](diagnostics/w310-git-inspector-after-1459-1430.patch) вместо базового #1496 брать [альтернативный #1496](diagnostics/w311-git-file-only-after-1459-1430-1495.patch). 95 тестов Git; отдельно не считать.
- #1497: Desktop `9b15dcc52eb2b99ae7720e26ad57788f4e3c9469`, отдельно и после #1493 на применение.
- [Замеры и совместимость](reports/w311.md): выгода при открытии одного файла, общий diff остаётся в All Files.

## W312

- #1498: Core Contracts `1f2dd17e279212ecd23acd61732758c390b496b8`, также применим к `8277b78dae7aa59ea5f94797fba973521fb0a6be`. Сам по себе не подключает хук. [Условный consumer Modules](diagnostics/w312-codex-hook-borrow-after-core-pin.patch) применять только после выхода Core SHA с этим API и согласованного repin шести зависимостей/lock; отдельно не считать.
- #1499: Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`, самостоятельный runtime-патч со старым pin, не требует #1498.
- #1500: Desktop `9b15dcc52eb2b99ae7720e26ad57788f4e3c9469` после #1490 проверен на применение. #1501: Extensions `71eb9807fb749508747f69b13ad947db4edf323d`, отдельно и после #1495 → #1496.
- [Нативный отчёт](reports/w312.md); полный PSS Desktop не замерялся.

## W313 — память на границах журнала, SDK и интерфейса

- #1502–#1505 самостоятельны на исходных ревизиях из [отчёта](reports/w313.md). #1503 также применим к текущему закреплённому в Modules Core `8277b78`. 
- Для #1505 после совмещённой серии W278 вместо базового патча использовать [альтернативу](diagnostics/w313-benchmark-guard-after-w278-stack.patch), проверенную с 51 тестом. Это один патч, а не пара.
- [Вариант проверки перепаковки](diagnostics/w313-archive-repack-comparison-only.patch) не считать готовым: почти весь пиковый расход операции остался в `prime_catalog`.
- Оптимизацию Codex после #1498/#1499 измерили парно: средний устойчивый расход не изменился, уменьшился только ранний локальный пик. В upstream ничего не переведено.

## W314 — проверка ответа хука и границы владения

- #1506–#1510 самостоятельны на исходных ревизиях из [отчёта](reports/w314.md). #1506 отдельно проверен на обоих Core `1f2dd17` и `8277b78`.
- [Потребитель Runtime](diagnostics/w314-runtime-validate-only-after-core-pin.patch) условный: требует #1499 и обновления Core pin после появления опубликованного Core с #1506. В A/B также включены #1498 и его отдельный условный потребитель. Не считать этот diff готовым патчем.
- #1509 добавляет полный OID к подробному Git status, но не переключает клиент Amend. Старые встроенные клиенты прошли проверку; сторонние строгие парсеры не тестировались.
- Для #1510 после локальной серии W278 использовать [альтернативу](diagnostics/w314-full-tree-coverage-after-w278-stack.patch) вместо базового патча. Совместная проверка с #1505: 27 тестов clean, 52 на стеке.

## W315 — время жизни проекции, черновика и каталога

- #1511, #1513 и #1514 самостоятельны на точных ревизиях из [отчёта](reports/w315.md). #1512 требует #1501; проверено и после #1495 → #1496 → #1501.
- Нативные измерения со всем деревом Core и воркеров приложены как диагностика на закреплённых сборках, не A/B новых патчей и не GUI. Диагностику каталога SQLite и периода выборок не считать патчами.

## W316 — границы сессии, вкладки и черновика

- #1515 и #1516 применяются на точной исходной базе из [отчёта](reports/w316.md). Если нанесён #1411, для #1516 использовать [этот вариант](diagnostics/w316-tab-animation-snapshot-after-1411.patch) вместо основного.
- #1517: Extensions 71eb9807 после #1495 → #1496 → #1501 → #1512. Современный Amend включается через точное head.hash Core #1509; без него сохраняется прежний путь. Ничего не отправляется автоматически.
- Modules диагностический вариант раннего освобождения истории повторяет уже опубликованный #1489 и не засчитывается. Измерения удаления относятся только к синтетическому headless-дереву и не моделируют закрытие вкладки Desktop.

## W317 — повторное открытие вкладки и освобождение воркеров

- #1518 применим к Desktop 9b15dcc отдельно и после #1516. [Отчёт](reports/w317.md).
- Гибернация и проверка `release_when_idle` измерены отдельно, меняется только синтетический профиль. Нет новой логики выгрузки, пересборки продукта или изменения defaults. Патч отчётчика со стримингом повторяет существующий #1355 и не входит в готовые.

## W318 — подтверждение готовности воркера и работа после сна

- #1519 применяется на Core 1f2dd17, #1520 на Desktop 9b15dcc. [Проверки и результаты](reports/w318.md).
- Сравнение хода после завершения воркеров измеряет существующий opt-in на синтетической модели, не эффект #1519, не время первого токена и не GUI. Однопроходный JSONL replay остаётся кандидатом: проверена проблема на штатном worker, но сборка и A/B патча ещё нужны.

## W319 — проверенное чтение журнала и повторное использование данных

- #1521 Modules `f01caab3`; #1522 Desktop `9b15dcc` отдельно и после #1484; #1523 Core `1f2dd17` отдельно и после #1511. [Проверки](reports/w319.md).
- #1524 Extensions `71eb9807` требует SDK #1370. Прежняя частота перепроверки, отличие заглушки от текста и смена режима сохранены.
- Измеренная экономия `rchar` у #1521 относится к логическому чтению worker. Холодный журнал действительно читается одним проходом в стабильном сценарии; live append и invalid rewrite покрыты отдельно. Не переводить эти числа в прирост FPS, всего хода или PSS.

## W320 — время жизни индексов, текста и адресов

- #1525 Desktop `9b15dcc5`, самостоятельно и после #1342 → #1508; #1526 Codex Models `f01caab3`; #1527 Extensions `71eb9807`; #1528 Core `1f2dd17`. [Проверки и диагностика](reports/w320.md).
- #1529 Modules `f01caab3` строго после #1409; с #1521 не связан. Сохраняет прежние ограничения для строк с большим запасом ёмкости.
- Замер до первого текста и памяти после простоя сравнивает существующую опцию `release_when_idle` и настройки по умолчанию на прежней сборке без GUI. Не A/B этих патчей, defaults не менялись.

## W321 — холодное чтение и время жизни промежуточных данных

- #1530 Modules `f01caab3` после #1448; #1531 Core `1f2dd17`; #1532 Extensions `71eb9807`, самостоятельно и поверх #1396 → #1436. [Отчёт и проверки](reports/w321.md).
- Новый эксперимент с фазами памяти использует уже опубликованный #1380 и прежние бинарники; не A/B новых патчей. Desktop эксперимент с новым парсером отклонён и в число патчей не входит.

- #1533 Modules `f01caab3` требует #1380 → #1473; не дробит журнал и не меняет wire. 50 000 строк проверены на codec; нативное stdio с 1 023 строками.

## W322 — замена истории, данные модели и обновление diff

- #1534 Core `1f2dd17`, самостоятельно и поверх #1480 → #1483; #1535 Modules `f01caab3`; #1536 Desktop `9b15dcc5`; #1537 Extensions `71eb9807`, самостоятельно и поверх #1341. [Проверки и замеры](reports/w322.md).
- Нативный тест формы журнала использует ранее опубликованный #1380, а не патчи этой пачки. Контроль Replace построен через типизированное хранилище; это не полный workflow compaction.

- #1538 Modules `f01caab3`, самостоятельно и после #1380 → #1473 → #1533. Не меняет число транзакций, формат или проверку целостности.

## W323 — владение данными и повторные чтения после Replace

- #1539 Modules `f01caab3`; #1540 Core `1f2dd17`; #1541 Desktop `9b15dcc5`; #1542 Extensions `71eb9807`, в том числе поверх #1375. [Проверки и диагностика](reports/w323.md).
- Контроль размера временного каталога относится к ранее собранному Core и прежнему #1380, не к эффекту новых патчей. Никаких новых требований к контракту или значений по умолчанию.

- #1543 Modules `f01caab3`, ветка `private-conversation`; самостоятельно и поверх #1486. Не накладывать вслепую поверх #1413/#1415/#1419: см. отчёт патча, их проверки остаются обязательными. #1541 проверен также поверх #1377→#1385→#1481 или отдельно #1497; прежнее пересечение #1481/#1497 не устранено данным патчем.

## W324 — прямой контроль памяти, диагностируемый fallback и пять локальных правок

- #1544 Core `1f2dd17`, самостоятельно и поверх #1531 → #1540; #1545 Modules `f01caab3`; #1546 Desktop `9b15dcc5`; #1547 Modules `f01caab3`, самостоятельно и после #1413 → #1415 → #1419; #1548 Extensions `71eb9807`, самостоятельно и после #1370 → #1524. [Проверки](reports/w324.md).
- Трассировка #1544 выключена в стандартной сборке. Нативный замер с достаточным временным местом использует неизменённые предыдущие бинарники, не является A/B новых патчей.

## W325 — настройки модели, буферы снимка и кэш diff

- #1549 Desktop `9b15dcc5`; #1550 Modules `f01caab3` (маркер Anthropic); #1552 Core `1f2dd17`, отдельно и после #1531 → #1540 → #1544; #1553 Extensions `71eb9807`, отдельно и после #1340. [Проверки и фазы памяти](reports/w325.md).
- #1551 Modules `f01caab3`: проверенный стек #1374 → #1413 → #1415 → #1419 → #1486 → #1547, затем #1551. Не на голый main.
- Измерения старого backend и отдельного диагностического запуска не являются A/B патчей W325 или #1540.

## W326 — уведомление о ревизии, каталог и настройки

- #1554 Desktop `9b15dcc5`, отдельно и рядом с #1549; #1555 Modules `f01caab3`; #1556 Core `1f2dd17`; #1557 Modules `f01caab3`; #1558 Extensions `71eb9807`, отдельно и после #1334. [Проверки](reports/w326.md).
- Рекомендация по более раннему #1540: полный функциональный A/B прошёл, но результат пика разнонаправленный и задержка до SSE в этих двух парах выросла. Не интегрировать ради ускорения без A/B релизных бинарников; 5 МиБ после готовности не доказывают снижение холодного пика. Это отдельная диагностика, не новый патч и не переписывание истории ветки.

## W327 — черновики, Quota и большие строки истории

- #1559 Desktop `9b15dcc5`; #1560 Modules `f01caab3`, в том числе после #1472; #1561 Core `1f2dd17`, в том числе после #1427 → #1476 → #1507 → #1556. [Проверки](reports/w327.md).
- #1562 Extensions `71eb9807` после #1558. #1563 Modules `f01caab3`, в том числе после #1409 → #1529.
- A/B #1540 с оптимизацией компилятора на момент публикации не завершён; вывод W326 для релизной сборки не подменяется этими локальными тестами.

### W328

#1564 после #1559 (Desktop); #1566 проверен отдельно и с #1441/#1448/#1482/#1530 (Modules, Anthropic); #1567 после #1409 (Modules, хранилище); #1568 после #1404 и #1558 (Extensions). #1565 проверен на указанной ревизии Core без дополнительного патча.

### W329

#1569–1572 применяются независимо к указанным базам. #1569 также проверен после #1549/#1554/#1559/#1564, #1570 после #1511/#1523, #1572 после #1375/#1542. Кандидат `w329-anthropic-consuming-json.patch` из diagnostics не входит в рекомендуемый стек: зависит от однопроходной сериализации reqwest и защищён постоянным тестом повторной отправки; имеет смысл прежде всего для больших вложений.

### W330

#1573 независимо, также проверен после #1354; #1574 после #1380 → #1473 → #1533; #1575 независимо, сверён после #1376/#1452. #1576 после #1379; проверено также на цепочке кэша до #1570. #1577 после #1378 → #1386 → #1391; #1383 добавляет метки, но не обязателен.

### W331

#1578 и #1580 независимы; #1578 также сверён с #1417. #1579 после #1409, проверен дополнительно с #1529/#1563/#1567. #1581 после #1378 → #1386 → #1391 → #1577.

### W332

#1582 после #1578; #1583, #1584, #1585 независимо на зафиксированных main, сверено также с соответствующими стеками из отчётов. Если используется #1398, #1584 применять после него. #1586 независимо, после #1580 при совмещении; порядок стека в отчёте.

### W333

#1587 и #1588 независимо, совместимые стеки перечислены в отчётах. #1589 после #1370; проверен также с #1524/#1548. #1590 и #1591 независимы на зафиксированном Modules main.

### W334

#1592, #1594 и #1595 независимо. #1593 после #1414, также сверён с #1402 → #1414 → #1416. #1352 и #1370 в SDK имеют более ранний конфликт друг с другом, не с #1595; подробности в отчёте. #1596 независимо на указанном Modules main.

### W335

#1597–1600 проверены независимо на указанных main, #1601 после #1374. Для #1524 и #1589 при уже установленном #1352 берите `diagnostics/w270-extensions-git-share-worktree-status-after-1352.patch` **вместо** обычного #1370; не применяйте оба. Эксперимент `w335-core-release-pages-after-large-background-resume.patch` только из diagnostics, не рекомендован для сборки продукта без проверки задержек и релизного A/B.

### W336: сверка выбранных цепочек

#1602 независимо; также проверен на двух цепочках Desktop из отчёта. Для совмещённой поздней цепочки Extensions заменяются (не дополняются) #1495 и #1517 файлами `w336-compat-1495-after-w270-1388-1459-1430.patch` и `w336-compat-1517-after-w270-1459-and-1495-1512.patch` в diagnostics. См. [порядок и проверки Extensions](reports/w336-extension-stack.md). #1580 перед #1586 при совмещении. #1601 требует #1374. После #1380 и #1473 возможен любой порядок #1533 и #1574; оба дают одно дерево. Отдельные патчи и дополнительные отчёты не означают, что все 1 598 патчей проверены в одной сборке.

### W337 и контроль 1 600

#1603 независимо; #1604 после #1427; #1605 после #1370 → #1388 (если уже #1352, вместо #1370 вариант W270); #1606 независимо либо после #1491 в совместной серии; #1607 после #1409 → #1567. **#1353 отложить:** отдельный тест повторного terminal в Responses теряет две строки; воспроизводится до и после #1606. Свежая серия провайдера без #1353 проходит 200/200; потеря реального HTTP-чата не установлена. Архивный патч и номер сохранены для исправления и воспроизводимости.

### W338

- #1610 требует SDK из #1370; если уже применён #1352, использовать совместимый вариант W270, указанный выше.
- Старый #1353 остаётся на hold. `diagnostics/w338-model-openai-terminal-buffer-recovery.patch` проверен отдельно на Modules `f01caab3` и в серии из 22 патчей без #1353. Если проверяете альтернативу в серии, ставьте только после #1606; на месте #1353 возникает конфликт с #1586. Не обязательный патч.

### W339

- #1615 применяется после #1409 и #1529, в этом порядке.

### W340

- #1618 требует SDK из #1370; если уже применён #1352, использовать совместимый вариант W270, указанный выше.

### W343

- #1634 применяется после #1629. #1631 совместим с #1612 в обоих порядках; изменения измерялись отдельно от базовой сборки.

### W344

- `diagnostics/w344-model-release-responses-rows-during-http-encoding.patch` — только для повторной проверки, не включать в рабочую серию по умолчанию. Локальный пик кодировщика ниже, но выигрыш по RSS не подтверждён, а время при 32 МиБ требует перепроверки. Тестировалось отдельно и после #1633.

### W348

- #1655 применяется самостоятельно либо после #1614; обратный порядок не поддержан.

### W349

- #1660 применяется после #1633.

### W350

- #1662 проверен на Core `9d7f2931`, в котором #1647 уже включён. Не применять старый #1647 повторно.
- При совместном применении #1666 ставить после #1661; обратный порядок не поддержан.

### W351

- #1667–1668: база Modules `4c8e784486d9c20924aabda298b792a90c42730a` на Core `9d7f2931`. В ней уже интегрированы изменения W338–W348. #1667 совместим с #1665 в обеих очередностях; #1668 самостоятелен.
- #1669: Extensions `0cad91a219e222282aa6f17eb022ced11c1c6105`, включает #1627.
- #1670 и #1672: Desktop `a44ed2e4` и `0357f118`, независимые файлы. Для сравнительных замеров `0357f118` и только одинаковая методика на обеих сборках.
- #1671: Core `9d7f2931da9ef564af8824a1d49e415856f427c2`, #0129 уже в базе. Это CLI `replay prompt`, не удалённый Workflow Replay.

### W352

- #1673 Core `9d7f2931`, #1350 уже в базе; других зависимостей нет.
- #1674 Desktop `0357f118`; проверены все 24 очередности вместе с #1657, #1663 и #1670.
- #1675 Extensions `0cad91a2`, совместим с #1659, #1664 и #1669.
- #1676 Modules `4c8e7844`, независим от #1665 и #1667: все шесть порядков дают одно дерево.
- #1677 Modules `4c8e7844`: обязательно применять **после #1668**, который добавляет общий путь для записей.

### W353

- #1678–1679: Modules `4c8e784486d9c20924aabda298b792a90c42730a`, зависимость Core остаётся `9d7f2931`. #1678 не зависит от изменения сериализации #1668/#1677. #1679 проверен в 24 порядках с #1665, #1667, #1676.
- #1680: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, где #1673 уже встроен. На старой базе сначала #1673.
- #1681: Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`; также проверен стек #1657, #1663, #1670, #1674.
- #1682: Extensions `0cad91a219e222282aa6f17eb022ced11c1c6105`; проверена совместимость серий #1659, #1664, #1669, #1675.

### W354

- #1683–1684: Modules `4c8e7844`, закреплённый Core `9d7f2931`. #1683 проверен отдельно и поверх #1668, #1677, #1678. #1684 проверен в 120 порядках с #1665, #1667, #1676, #1679.
- #1685: Extensions `c8513f8b9cda31d6cebe82897ed2fd54f25dd417`, #1659/#1664/#1669/#1675 уже в этой базе. Совместим с #1682 в обоих порядках.
- #1686: Desktop `0357f118`, проверен отдельно и вместе с #1681 и прежними правками вкладок.

### W355

- #1687 Desktop `0357f118` с контрактами, закреплёнными на `9d7f293`. Проверены предыдущие правки пути отправки.
- #1688–1689 Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, закреплён Core `2f866df3`. В `08d0d2f` уже интегрированы #1660, #1661, #1665–1668, #1676–1677. Независимые файлы Storage и Model.
- #1690 Extensions `c8513f8b9cda31d6cebe82897ed2fd54f25dd417`, совместим с #1682 и #1685 во всех шести очередностях.
- #1691 Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`; также проверен поверх #1344, #1454, #1626.

### W356

- #1692: Modules `02dfd4b`, совместим с #1688 и проверен в сочетании с ним; два SQLite-прохода сохранены.
- #1693: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`.
- #1694: Modules `02dfd4b` с точным Core `2f866df3`; 24 порядка с #1679/#1684/#1689.
- #1695: Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`.
- #1696: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, внешний контракт TPS не менялся. Для live/TTFT нужен источник generation_metrics в Desktop, отсутствующий в `0357f118`.

### W357

- #1697 и #1699: Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`, независимые файлы. #1697 не прерывает уже начавшийся HTTP.
- #1698: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, **после #1693**.
- #1700–1701: Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`. #1700 совместим со стеком #1679/#1684/#1689/#1694; #1701 совместим с перечисленной в отчёте серией Storage и Model.
- #1702: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, совместим с #1682/#1685/#1690/#1696.

### W358

- #1703–1704: независимые файлы Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`.
- #1705 и #1707: Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` с Core `2f866df3`; независимые части storage и model-pack.
- #1706: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`; допускает три позиции рядом с #1693 → #1698; их порядок не меняется.
- #1708: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, совместим с #1682/#1685/#1690/#1696/#1702.

### W359

- #1709 и #1712: независимые части Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, Core закреплён на `2f866df3`. Проверены также стеки из соответствующих отчётов.
- #1710 и #1714: Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`, независимые области. #1710 проверен с #1699 и #1704, #1714 с #1703.
- #1711: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, совместим с #1680/#1691/#1693/#1698/#1706.
- #1713: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, проверен на чистой и поверх серии #1682–1708.

### W360

- #1715 Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, штатная проверка журнала, не живой путь #1468.
- #1716 и #1719 Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`, разные области. #1719 проверен поверх #1703/#1714.
- #1717 и #1720 Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` с Core `2f866df3`, отдельные части workflow и storage. Совместимые серии описаны в отчётах.
- #1718 Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, проверен со стеком до #1713. Время жизни Node при вытеснении SVG не изменено.

### W361

- #1721 Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, самостоятелен и проверен в обоих порядках с #1715 и ещё шестью патчами. Цифры журнала приведены поверх #1715.
- #1722 и #1725: независимые части Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`. #1725 проверен с #1703/#1714/#1719.
- #1723 и #1726: Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, точный Core `2f866df3`, независимые части. #1723 проверен вместе с #1707; #1726 со стеком #1678–1720.
- #1724: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`; также проверен поверх ранее опубликованных SDK и Files.

### W362

- #1727 и #1732: Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, точный Core `2f866df3`; независимые области. #1727 проверен также на стеке с #1726. #1732 — восемь позиций в серии до #1717.
- #1728: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, **обязательно после #1721**, #1715 допустим независимо.
- #1729 и #1731: независимые файлы Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`.
- #1730: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1` и стек до #1724. Отброшены аргументы только не принятых обновлений, предыдущий план сохранён.

### W363

- #1733: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`; **после #1721 → #1728**, #1715 совместим. Редактирование аргументов инструмента не затронуто.
- #1734, #1737 и #1738: независимые файлы Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, точный Core `2f866df3`. #1734 проверен со стеком 20 патчей; #1738 со стеком до #1732.
- #1735: Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`, API и vendor не менялись.
- #1736: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1` и стек до #1730.

### W364

- #1739, #1740 и #1743: Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` с точным Core `2f866df3`, независимые части workflow, storage и package.py; проверенные серии в отчётах. Замер #1740 поверх #1720.
- #1741: Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`.
- #1742: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, **после #1736**.
- #1744: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, самостоятелен, также проверен в перестановке с 10 патчами.

### W365

- #1745: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, проверен с 12 предыдущими патчами.
- #1746: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, **после #1721 → #1728 → #1733**. Подготовка запроса сохранена.
- #1747 и #1748: разные файлы Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`. #1748 независим, замеры пика приведены вместе с #1725.
- #1749 и #1750: разные части Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`. #1750 **обязательно после #1739** и только полная замена, частичная и append не менялись.

### W366

- #1751: Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`, **после #1721**. Также проверен полный стек из отчёта.
- #1752: Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`, независимо от соседей.
- #1753: Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, проверен со стеком из 13 патчей.
- #1754 и #1755: разные части Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, закреплён Core `2f866df3`.

### W367

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1756 самостоятельно.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1757 и #1761 самостоятельно; #1382 уже в базе, #1703 опционален для упаковки Source.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1758 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1759 самостоятельно, для #1760 сначала #1689.

### W368

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1762 самостоятельно.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1763 и #1765 самостоятельно, #1672 опционален.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1764 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1766 после #1717.

### W369

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1767 и #1772 самостоятельно; #1372 уже в базе.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1768 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1769 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1770 самостоятельно, #1709 необязателен; перед #1771 применить #1694 → #1717 → #1766.

### W370

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1773 и #1778 самостоятельно, #1772 необязателен для стенда.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1774 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1775 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1776 после #1759; #1777 после #1694 → #1700 → #1717 → #1766 → #1771.

### W371

- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1779 самостоятельно; с #1774 исчезает и временный снимок при показе.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1780 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1781 после #1683; #1782 самостоятельно.
- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1783 самостоятельно; #1772/#1778 необязательны.

### W372

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1784 и #1788 самостоятельно. Для #1788 предыдущие патчи стенда опциональны.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1785 после #1779, #1774 опционален.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1786 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1787 и #1789 самостоятельно.

### W373

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1790 и #1794 самостоятельно; для воспроизведения большого выигрыша полного стенда #1794 добавить #1783 и #1788.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1791 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1792 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1793 самостоятельно; #1795 после #1694 → #1717 → #1766 → #1771.

### W374

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1796 и #1798 самостоятельно.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1797 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1799 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1800 после #1694 → #1717 → #1766 → #1771 → #1795.

### W375

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1801 самостоятельно, #1804 после #1798.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1802 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1803 и #1805 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1806 после #1745.

### W376

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1807 самостоятельно; #1810 после #1798 → #1804.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1808 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1809 и #1811 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1812 самостоятельно.

### W377

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1813 самостоятельно; #1817 после #1798 → #1804, #1810 опционален и проверен.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1814 самостоятельно; #1808 опционален.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1815 после #1718.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1816 и #1818 самостоятельно.

### W378

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1819 и #1822 самостоятельно.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1820 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1821 и #1823 самостоятельно; в накопленной серии #1823 проверен после #1739 и #1750.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1824 после #1713.

### W379

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1825 самостоятельно, #1828 после #1822.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1826 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1827 и #1829 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1830 самостоятельно.

### W380

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1831 самостоятельно; #1834 после #1788.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1832 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1833 и #1835 самостоятельно; при совместном использовании #1833 ставить после #1821.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1836 самостоятельно.

### W381

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1837 самостоятельно, #1840 после #1788 → #1834.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1838 самостоятельно; #1832 опционален.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1839 и #1841 самостоятельно.

### W382

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1842 и #1845 самостоятельно.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1843 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1844 самостоятельно; диагностика прежнего отложенного кандидата в отчёте.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1846 самостоятельно; #1841 необязателен.

### W383

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1847 и #1850 самостоятельно; при совместном применении #1772 ставить перед #1850.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1848 самостоятельно, #1843 необязателен.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1849 и #1852 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1851 самостоятельно, только тестовая фикстура.

### W384

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1853 и #1856 самостоятельно.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1854 после #1843 → #1848.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1855 после #1749, #1857 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1858 после #1736 → #1742.

### W385

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1859 и #1862 самостоятельно.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1860 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1861 и #1863 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1864 самостоятельно.

### W386

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1865 и #1868 самостоятельно.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1866 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1867 после #1720; #1869 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1870 самостоятельно.

### W387

- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1871 самостоятельно.
- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1872 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1873 после #1720 → #1849; #1874 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1875 самостоятельно.

### W388

- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1876 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1877 самостоятельно; #1878 после #1789.
- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1879 и #1880 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1881 самостоятельно.

### W389

- Desktop `0357f118a693a53f3e87d705c807f6943b89ee26`: #1882 самостоятельно.
- Modules `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`: #1883 самостоятельно.
- Core `2f866df31d846e56c982312f7595e3c3e52d6e1c`: #1884 и #1885 самостоятельно.
- Extensions `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`: #1886 самостоятельно.

### W390

- Desktop #1887: `0357f118a693a53f3e87d705c807f6943b89ee26`.
- Modules #1888 и #1891: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`.
- Core #1889: `2f866df31d846e56c982312f7595e3c3e52d6e1c`. Это стенд, не продукт.
- Extensions #1890: `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`; не применяется к `0cad91a2` из закреплённой поставки.
- Патчи самостоятельны. У #1891 прежний кодек сохраняется для сложных и потенциально невалидных входов; кандидат W389 не нужен.

### W391

- Desktop #1892: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Core #1893 и #1896: `2f866df31d846e56c982312f7595e3c3e52d6e1c`, самостоятельно; #1896 меняет только стенд.
- Modules #1894: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` → #1793 → #1883 → #1894, #1888 необязателен.
- Extensions #1895: `351e506975f4e8edb8f022e4e2abe55bdfc9deb1` → #1745 → #1895. #1806 совместим в любом порядке после #1745. Сохраняйте #1895 вместе с #1745 при использовании сторонних расширений.
- Modules #1897: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно.

### W392

- Desktop #1898: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Modules #1899 и #1903: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно.
- Core #1900 и #1901: `2f866df31d846e56c982312f7595e3c3e52d6e1c`, самостоятельно; #1900 только стенд.
- Extensions #1902: `351e506975f4e8edb8f022e4e2abe55bdfc9deb1` → #1718 → #1745 → #1895 → #1902. Пересобрать Mermaid с его SDK.

### W393

- Desktop #1904: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Modules #1905: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` → #1793 → #1883 → #1894 → #1905. #1899 необязателен.
- Core #1906–1907: `2f866df31d846e56c982312f7595e3c3e52d6e1c`, самостоятельно; #1906 только стенд.
- Extensions #1908: `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, самостоятельно.
- Modules #1909: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно.

### W394

- Desktop #1910: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Modules #1911 и #1915: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно.
- Core #1912: `2f866df31d846e56c982312f7595e3c3e52d6e1c` → #1868 → #1879 → #1912; это стенд.
- Core #1913: `2f866df31d846e56c982312f7595e3c3e52d6e1c` → #1880 → #1893 → #1913.
- Extensions #1914: `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, самостоятельно на этой базе; на `0cad91a2` отдельно не применяется.

### W395

- Desktop #1916: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Modules #1917: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` → #1803 → #1917.
- Core #1918: `2f866df31d846e56c982312f7595e3c3e52d6e1c`, самостоятельное изменение стенда.
- Core #1919: `2f866df31d846e56c982312f7595e3c3e52d6e1c` → #1880 → #1893 → #1913 → #1919.
- Extensions #1920: `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, самостоятельно.
- Modules #1921: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно.

### W396

- Desktop #1922: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Modules #1923: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` → #1911 → #1923; это частный SQLite API.
- Core #1924 и #1925: `2f866df31d846e56c982312f7595e3c3e52d6e1c`, самостоятельно; #1924 только стенд.
- Modules #1926: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно.
- Extensions #1927: `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, самостоятельно.

### W397

- Desktop #1928: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Modules #1929 и #1933: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно.
- Core #1930 и #1931: `2f866df31d846e56c982312f7595e3c3e52d6e1c`, самостоятельно; #1930 только стенд. Замер #1931 проводился вместе с #1925, но зависимости нет.
- Extensions #1932: `351e506975f4e8edb8f022e4e2abe55bdfc9deb1`, самостоятельно.

### W398

- Desktop #1934: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Modules #1935: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` → #1688 → #1935; #1933 независимо.
- Core #1936: свежий `eaf1a4a433fb773f6031e7a17749eb695aaf453f`, самостоятельно, только стенд.
- Core #1937: `eaf1a4a433fb773f6031e7a17749eb695aaf453f` → #1925 → #1937. #1931 также использован в замере, но не нужен для применения.
- Extensions #1938: свежий `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.
- Modules #1939: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно.

### W399

- Desktop #1940: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Modules #1941: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` → #1688 → #1935 → #1941.
- Core #1942: `eaf1a4a433fb773f6031e7a17749eb695aaf453f`, самостоятельно, только стенд.
- Core #1943: `eaf1a4a433fb773f6031e7a17749eb695aaf453f` → #1925 → #1937 → #1943; #1931 нужен для воспроизведения замера, а не применения.
- Modules #1944: `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно.
- Extensions #1945: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.

### W400

- Desktop #1946: `0357f118a693a53f3e87d705c807f6943b89ee26`, самостоятельно.
- Modules #1947: нативно `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe` → #1688 → #1935 → #1941 → #1947. На `8dd272d7ed9d3d92f8eb271060768f643b7c042a` #1688 уже есть: #1935 → #1941 → #1947, проверено применение исходников.
- Core #1948: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f`, самостоятельно; только опциональная проверка стенда.
- Core #1949: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f` → #1925 → #1937 → #1943 → #1949; для замера также #1931.
- Extensions #1950: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.
- Modules #1951: нативно `02dfd4bbc7c6bcbe84a3bb888e86ce97b5c80abe`, самостоятельно; на новом `8dd272d7ed9d3d92f8eb271060768f643b7c042a` проверено только применение исходников.

### W401

- Desktop #1952 и #1954: `6155a5724c5d4857846277cff2f00f1cda79fbeb`, независимо. На этой базе вместо старого #1940 используйте [1940-adapted-for-desktop-6155a572.patch](diagnostics/1940-adapted-for-desktop-6155a572.patch), не поверх старого; это не новый патч счётчика.
- Modules #1953: `8dd272d7ed9d3d92f8eb271060768f643b7c042a` → #1935 → #1941 → #1947 → #1953; #1688 встроен.
- Core #1955: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f` → #1925 → #1937 → #1943 → #1955; измерено с #1931 и #1949.
- Extensions #1956: `8364c40c6aa64858effa13461cecd1476e6149dc`, независимо.

### W402

- Desktop #1957 и #1959: `6155a5724c5d4857846277cff2f00f1cda79fbeb`, самостоятельно; #1959 только стенд.
- Modules #1958 и #1962: `8dd272d7ed9d3d92f8eb271060768f643b7c042a`, самостоятельно. #1962 заменяет отложенный вариант W401, их не объединять.
- Core #1960: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f` → #1925 → #1937 → #1943 → #1955 → #1960; измерено с #1931 и #1949.
- Extensions #1961: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.

### W403

- Desktop #1963 и #1965: `6155a5724c5d4857846277cff2f00f1cda79fbeb`, отдельно; при совместном применении #1959 установить перед #1965. #1965 только стенд.
- Modules #1964: `8dd272d7ed9d3d92f8eb271060768f643b7c042a`, самостоятельно; приведённый замер с #1958.
- Core #1966: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f`, самостоятельно; для эффекта хранения пересобрать Modules с соответствующими contracts.
- Extensions #1967: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.
- Modules #1968: `8dd272d7ed9d3d92f8eb271060768f643b7c042a` → #1962 → #1968.

### W404

- Desktop #1969 и #1971: `6155a5724c5d4857846277cff2f00f1cda79fbeb`, самостоятельно; #1971 только стенд.
- Modules #1970 и #1974: `8dd272d7ed9d3d92f8eb271060768f643b7c042a`, самостоятельно.
- Core #1972: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f`, самостоятельно.
- Extensions #1973: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.

### W405

- Desktop #1975: `6155a5724c5d4857846277cff2f00f1cda79fbeb`, самостоятельно.
- Desktop #1977: `6155a5724c5d4857846277cff2f00f1cda79fbeb` → #1959 → #1977, только стенд.
- Modules #1976 и #1980: `8dd272d7ed9d3d92f8eb271060768f643b7c042a`, самостоятельно.
- Core #1978: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f`, самостоятельно.
- Extensions #1979: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.

### W406

- Desktop #1981: `6155a5724c5d4857846277cff2f00f1cda79fbeb`, самостоятельно.
- Desktop #1983: `6155a5724c5d4857846277cff2f00f1cda79fbeb` → #1959 → #1977 → #1983. Для штатных журналов стенда после #1977 обязательно включить #1983; проверка только офлайн.
- Modules #1982 и #1986: `8dd272d7ed9d3d92f8eb271060768f643b7c042a`, самостоятельно.
- Core #1984: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f`, самостоятельно.
- Extensions #1985: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.

### W407

- Desktop #1987 и #1988: `6155a5724c5d4857846277cff2f00f1cda79fbeb`, самостоятельно; #1988 только стенд. Для сравнения сборок использовать один runner по обе стороны.
- Core #1989: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f`, самостоятельно.
- Extensions #1990: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.
- Modules #1991 и #1992: `8dd272d7ed9d3d92f8eb271060768f643b7c042a`, самостоятельно.

### W408

- Desktop #1993 и #1995: `6155a5724c5d4857846277cff2f00f1cda79fbeb`, самостоятельно. Для замера #1993 также был #1975; #1995 только стенд.
- Modules #1994: `8dd272d7ed9d3d92f8eb271060768f643b7c042a`, самостоятельно; в общей серии ставить после #1992.
- Core #1996: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f`, самостоятельно.
- Extensions #1997: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.
- Modules #1998: `8dd272d7ed9d3d92f8eb271060768f643b7c042a`, самостоятельно.

### W409

- Desktop #1999 и #2001: `aac0fbcbbaf5e676d9aa8d17ab91931a37b53199`, самостоятельно; #2001 только стенд. Замер #1999 также проведён с #1975.
- Modules #2000: `8dd272d7ed9d3d92f8eb271060768f643b7c042a` → #1992 → #2000; #1994 совместим и необязателен.
- Core #2002: `bf88b8cba9164dfc545f44cbcc297f1b5e30112f`, самостоятельно; чтобы получить эффект в коде модулей, пересобрать с нужными контрактами.
- Extensions #2003: `8364c40c6aa64858effa13461cecd1476e6149dc`, самостоятельно.
- Modules #2004: `8dd272d7ed9d3d92f8eb271060768f643b7c042a`, самостоятельно.
