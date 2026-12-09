# Proteus: снижение связности

Независимый пакет поверх трёх исходных репозиториев, не часть переезда P5–P9. Ничего не применять пачкой к этому репозиторию.

| Файл | Исходный репозиторий / точная база | Проверка |
|---|---|---|
| [Выбор модели при сбое каталога](ready/0001-model-catalog-degradation.patch) | Extensions `8f6e8231ade897cf3201626769321810fabd3e3d` | Оба новых теста падали до патча, после 23/23 на сокращённом нативном стенде без SDK HTTP, с локальными версиями зависимостей. Не полный `--locked` и не Desktop. |
| [Каталог OpenCode Go при подготовке запроса](ready/0002-go-catalog-request-order.patch) | Modules `10c2fdfe797ce7777750bb85e88b5e5bb82e0b2e`; Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf` | До патча 0/1, после 1/1 на точных исходниках с исходным Cargo.lock, без запроса к провайдеру. |
| [Один снимок настроек модели](ready/0003-core-settings-snapshot.patch) | Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf`; рабочие модули `10c2fdfe797ce7777750bb85e88b5e5bb82e0b2e` | До патча сценарий терял настройку при одновременной смене провайдера; после прошли 17/17 нативных тестов AppServer session_model с настоящим JSONL-воркером и тестовой моделью, без GUI и Portable. |
| [Обновление списка Files независимо от Git](candidates/files-refresh-while-git-pending.patch) | Extensions `8f6e8231ade897cf3201626769321810fabd3e3d` | Форматирование и применимость, без нативного прогона. |
| [Диагностика готовности HTTP и перерисовки](diagnostics/sdk-http-completion-regression.patch) | Extensions `8f6e8231ade897cf3201626769321810fabd3e3d` | Диагностический тест, не исправление. Применимость и разбор Rust, без нативного прогона и без проверки реального stdio-цикла. |
| [Диагностика четырёх отказов проверки изоляции](ready/0004-shell-isolation-diagnostics.patch) | Modules `10c2fdfe797ce7777750bb85e88b5e5bb82e0b2e` | 1 нативный синтетический тест, четыре причины по-прежнему дают отказ. Реальный bwrap не запускался; причина сбоя машины не установлена. |
| [Отдельный источник видимости моделей](ready/0005-model-shared-route-visibility.patch) | Extensions `8f6e8231ade897cf3201626769321810fabd3e3d` **после ready/0001** | 23/23 на том же сокращённом нативном стенде без SDK HTTP. Кнопка и меню делят правило доступности, не зависят друг от друга. |
| [Различать этап запуска модуля и системную причину](ready/0006-core-worker-startup-diagnostics.patch) | Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf` | 1 синтетический нативный тест, без запуска воркера; тип системной ошибки сохраняется до существующей строковой границы. Не исправляет внутренний отказ bwrap. |
| [Полнота разделов настроек провайдера](ready/0007-provider-schema-completeness.patch) | Modules `10c2fdfe797ce7777750bb85e88b5e5bb82e0b2e` | До правки проверка обнаружила, что database_path OpenCode Go без раздела. После 7/7 нативных тестов схемы с исходным lock, без запросов к моделям. |
| [Перерисовка расширения при готовом HTTP-ответе](candidates/sdk-http-completion-redraw.patch) | Extensions `8f6e8231ade897cf3201626769321810fabd3e3d` | Кандидат: Rustfmt и прямое/обратное применение проверены. Нативный тест с каналом в памяти не собран: в офлайн-кэше нет ureq, полное разрешение workspace останавливается ещё на roxmltree. |
| [Раскрытие строки не сбрасывает индекс ходов](ready/0012-desktop-disclosure-timeline-index.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Целевой Rust-стенд с подставным UI: 1/2 до, 2/2 после. Полный GPUI-тест добавлен, но не запускался. FPS не замерялся. |
| [Текстовый процент контекста не ограничен кольцом](ready/0013-context-usage-percent.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Регрессия 100 вместо 150 воспроизведена; после четыре unit-теста на сокращённом стенде без HTTP. Полный Desktop и стандартный locked workspace не запускались. |
| [Общий лаунчер сохраняется при обновлении модулей](ready/0014-portable-keep-shared-launcher.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Негативная проверка на старом коде; после 35/35 синтетических тестов упаковщика. Полный Portable, установка и процессы не запускались. |
| [Настройки Anthropic читают то же значение кэширования, что и модель](ready/0015-model-form-prompt-cache-fallback.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | На базе форма неверно показывала true; после 8/8 нативных тестов схемы, без провайдера/GUI. Совместимо с ready/0007. |
| [Попап бейджа больше не завязан на перенос панелей](ready/0016-desktop-typed-badge-popup.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 2 изолированных Rust-сценария с подставным GPUI, формат и прямое/обратное применение. Реальное окно не проверялось; не исправляет свежесть кэша после отката выбора. |
| [Отображение сжатой истории переиспользует видимый текст](ready/0017-core-compaction-owned-transcript-text.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | На ограниченном нативном стенде: тест буфера падал до правки и прошёл после; 8 сценариев прямой проверки render_causal совпали по всем строкам до и после. Синтетические записи в памяти, без хранения по RPC, полного Cargo и измерения памяти приложения. |
| [Закреплённая сборка не зависит от соседнего рабочего дерева](ready/0018-portable-pinned-source-independence.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | RED/GREEN синтетическая проверка зацикленной ссылки, Git подставлен; проверки pin и dirty не менялись. Без сборки Portable. |
| [Usage отличает неизвестное число токенов от нуля](ready/0019-usage-preserve-unknown-token-count.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | RED 0 вместо «—», после 7/7 на изолированном Rust-стенде. Запросы с неполными данными не входят в оценку цены; тарифы и HTTP не менялись. |
| [Заголовок цепочки сверяет текущего владельца перед раскрытием](ready/0020-tool-chain-header-current-owner.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 1/3 до и 3/3 после в Rust-проверке реальной группировки с подставным UI. Полный GPUI не запускался. |
| [Пустое название модели заменяется стабильным ID](ready/0021-model-go-nonblank-label.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | RED на пустом имени, после 2/2 нативных тестов каталога с кэшированными зависимостями; провайдер и GUI не запускались. |
| [Состояние навигации попапа хранится явно](ready/0022-desktop-popup-navigation-state.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 4 изолированных Rust-теста с подставным GPUI, перенос дерева/ключей без копии. Кэш и публичный протокол не менялись; не исправляет устаревшее состояние при отклонении выбора. |
| [Живая заметка сжатия привязана к активному ходу](ready/0023-core-live-compaction-note-turn.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | 31+1 до, 32/32 после на изолированном нативном стенде TurnProgress. Маршрутизация, журнал и запуск Core не менялись. |
| [Публикация тех же байтов проверенного манифеста](ready/0024-portable-publish-checked-source-manifest.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | RED/GREEN 1/1 на локальном синтетическом assets(), правила проверки неизменны, без Portable/CI. |
| [Context Pack сравнивает поля результата отдельно](ready/0025-context-pack-search-field-key.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Регрессия на переносе строки; 9 тестов на данных в памяти, без обхода файлов/провайдера. |
| [Раскрытие длинного вывода сохраняет видимый префикс](ready/0026-tool-format-retain-visible-prefix.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 6/8 до и 8/8 после на точных Rust-функциях. Лимиты, полный текст и UTF-8 сохранены; GUI не запускался. |
| [Shimmer объединяет одинаковые участки до создания TextRun](ready/0027-desktop-shimmer-coalesce-equal-runs.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 2/2 на извлечённых функциях с точной цветовой математикой. 19→1 сегмент у статичной тестовой строки; FPS и GPUI не измерялись. |
| [Markdown строит общий префикс ссылок один раз](ready/0028-markdown-share-reference-header.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | 64 модульных проверки на изолированном Rust-стенде с точными parser crates и кэшированным SDK. 33→1 сборок префикса в синтетике; тёплый вывод равен холодному. Не замер скорости/ОЗУ и не полный locked Cargo. |
| [Поиск графа Git переиспользует ASCII-буфер](ready/0029-git-view-ascii-search-buffer.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | 4 целевых теста извлечённого поиска. 4 100→4 обращений к аллокатору на 4 096 синтетических коммитах, совпадения и Unicode без изменений. Без Git/GUI и общего измерения. |
| [Отступ только по видимым участникам цепочки](ready/0030-thread-visible-member-padding.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 1/3 до и 3/3 после на точных функциях с подставной геометрией; без окна. |
| [Путь сессии копируется только при допуске запроса](ready/0031-content-queue-copy-path-on-admission.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 10/10 на изолированном Rust-стенде, 999→0 аллокаций для повторов одной синтетической сессии; проверки владельца и ревизии сохранены. |
| [Форма Context Pack переносит уже созданные значения](ready/0032-context-schema-owned-defaults.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Три схемы и неизвестный ID совпали побайтно; 1 целевой офлайн-тест. |
| [Один замер общего заголовка в смежной группе меню](ready/0033-desktop-picker-shared-group-width.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 4 теста точных методов с подставной геометрией; 2 002→1 004 вызова измерения на 1 000 опций, ширина та же. Не замер GPUI. |
| [DisplayTail использует общий сериализатор истории](ready/0034-modules-display-tail-owned-records.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | RED на копии буфера, 6/6 native изолированных проверок после, байты ответа/флаги те же. Без writer/IPC. |
| [Открытие истории ищет подпись инструмента только для активного хода](ready/0035-desktop-session-lazy-tool-caption.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 3/5 до и 5/5 после, exact apply_snapshot/Feedback с подставным источником; 50 000→0 синтетических проверок для idle. Без GUI. |
| [Дерево Files не копирует уже выделенные подписи](ready/0036-files-listing-owned-labels.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | RED/GREEN владение строками; 29/29 точных tree/path unit на ограниченном стенде с cached SDK без HTTP/GUI. Порядок, сворачивание и файловые операции неизменны. |
| [Текст и JSON используют одну активную модель](ready/0037-core-config-active-model-display.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | 2/2 изолированных Rust-теста с 6 вариантами; ожидаемое изменение только строки model. С #0003 в обоих порядках одинаковое дерево. Без полного Cargo/модели. |
| [Переименование инструмента обновляет карточку](ready/0038-desktop-transcript-tool-name.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | 2/3→3/3 isolated exact transcript with stub wire; no GPUI, arguments/routing unchanged. |
| [Stepper передаёт готовые подписи без повторного копирования](ready/0039-model-stepper-reuse-labels.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | 23/23 на ограниченном native no-HTTP SDK, RED/GREEN владение; без GUI. |
| [Ready отличает путь к файлу от пути с требованием каталога](ready/0040-portable-executable-directory-suffix.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Синтетические случаи RED, после 9/9 тестов Ready. Исполняемые файлы не запускались. |
| [Один подсчёт инструментов для text и Mermaid](ready/0041-core-inspect-shared-tool-count.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | 2 isolated Rust tests, 43 690 проверок двух форматов побайтно; без запуска Core. |
| [Настройки окна копируются только при смене ревизии](ready/0042-desktop-visual-prefs-revision-before-copy.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | A/B exact methods с GPUI stub, 1456→0 аллокаций для no-op синтетического уведомления, содержимое и отключённый scope сохранены. Без окон и PSS. |
| [Некорректное значение не ломает форму возможностей модели](ready/0043-model-form-invalid-capability-notice.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | RED wire schema validation, GREEN 8/8 offline. Ошибка отмечается в поле без раскрытия значения; исходный конфиг не меняется. Отдельно проверен прежний отказ адаптера до создания HTTP-клиента, без сетевых запросов. |
| [#0044](ready/0044-desktop-share-unsent-row.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Одна разметка черновиков и очереди, отдельные действия сохранены. 36 изолированных сравнений разметки; без окна. |
| [#0045](ready/0045-modules-session-list-facts.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Общие превью и счётчик отдельно от актуального описания. 1 целевой Rust-тест на данных в памяти; без реального хранилища. |
| [#0046](ready/0046-core-compact-tool-builder-merge.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Карточки инструментов после сортировки. 77 побайтовых сравнений JSON; на синтетическом стенде пик запрошенной памяти 481826 → 304260 Б, не PSS. |
| [#0047](ready/0047-desktop-retain-embedded-editor-scrollbar.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Один рендерер полосы на экземпляр встроенного редактора. Изолированно 502 → 1 созданий; без окна и FPS. |
| [#0048](ready/0048-extensions-share-quota-bucket-title.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Единое название лимита для карточки и бейджа. 12 тестов отображения, без HTTP. |
| [#0049](ready/0049-desktop-test-reuse-launcher-fixture-code.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Делит скомпилированный код, не модуль или моки. 20 тестов до и после; 12 → 1 чтений кода; локальная медиана 56 → 47 мс, не CI. |
| [#0050](ready/0050-desktop-share-sidebar-tab-id.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Один ID вкладки на строку и только имя папки в подсказке; 768 сравнений со стендом, без GPUI. |
| [#0051](ready/0051-modules-saturate-provider-usage.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Общее насыщающее преобразование токенов OpenAI и Anthropic; 6 целевых тестов на синтетических ответах. |
| [#0052](ready/0052-core-borrow-inactive-model-groups.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Неактивные модели группируются один раз; 288 совпадений JSON и порядка чтения кэша, 6042 → 3303 вызова аллокатора на синтетике, без HTTP. Совместим с #0003 и #0037. |
| [#0053](ready/0053-desktop-retain-tree-animation-key.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Ключ анимации строится при переключении, не на кадре; 240 → 0 повторных форматирований за 60 моделируемых кадров. |
| [#0054](ready/0054-extensions-plan-select-owned-options.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Один источник ID и без повторной сериализации параметров; 3 теста, одинаковые JSON и на 4 вызова аллокатора меньше на страницу на стенде. |
| [#0055](ready/0055-desktop-stable-vendor-test-projection.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Порядок ключей больше не переписывает тестовый Cargo.toml; 5 изолированных тестов, без Cargo и CI. |
| [#0056](ready/0056-desktop-index-small-history-page.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Индекс совпадений малой страницы не хранит весь хвост. 4 изолированных проверки и 1600 совпадений; 6 438 444 → 26 200 запрошенных байт для 50 поверх 50 000 с пересечением, не PSS. |
| [#0057](ready/0057-modules-share-catalog-reasoning-projection.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | В JS-каталоге обновляются только поля режима рассуждения, без второй карточки. 2 теста и 36 совпадений JSON, без HTTP. |
| [#0058](ready/0058-core-bound-transcript-tool-rows.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Пропуск текстового хвоста после последней карточки инструмента. 13 проверок, 64 совпадения, совместим с #0017 и #0023; синтетический поиск 19,16 → 0,068 мс на 128 запросах с хвостом 50 000. |
| [#0059](ready/0059-desktop-decode-widget-tones-without-string.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Разбор Tone по ссылке без временной строки, формат и диагностика прежние. 3 проверки с кэшированным serde_json 1.0.151; 3011 → 11 аллокаций на 3000 значениях в from_str. |
| [#0060](ready/0060-extensions-reserve-plain-text-buffer.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Начальный буфер простого текста учитывает исходный размер; 64 модульных теста и 5 побайтовых сравнений JSON с кэшированным SDK, без GUI. |
| [#0061](ready/0061-desktop-report-invalid-license-type.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Проверка лицензий сообщает неверный тип и продолжает обход; без изменения допуска. 10 синтетических тестов, без CI. |
| [#0062](ready/0062-desktop-share-scroll-viewport-anchor.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Видимые строки и края страницы используют готовый якорь. 51 840 синтетических сравнений; 129 → 1 захват якоря для 128 строк, без нативного окна. |
| [#0063](ready/0063-desktop-share-icon-surface-background.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Одна композиция общего фона окна для статусных цветов. 6 изолированных проверок; цвета побитово равны, 10 → 5 смешиваний. |
| [#0064](ready/0064-core-check-empty-session-without-preview.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Предикат пустой сессии не строит выбрасываемое превью. 1 154 сценария совпали на стенде с имитацией view lock, без HTTP, совместим с #0023. |
| [#0065](ready/0065-modules-encode-memory-chunks-one-at-a-time.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Результаты памяти кодируются по одному, без общего промежуточного списка. 2 офлайн-теста на инертных данных и двойнике хранилища, одинаковые байты. |
| [#0066](ready/0066-extensions-mark-incomplete-git-count.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | При обрезанном списке бейдж Git показывает нижнюю границу или неизвестное число. 2 изолированных теста на восьми сценариях; без HTTP и Git. |
| [#0067](ready/0067-desktop-report-both-release-pins.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Сообщение проверки закреплённого исходника показывает ожидаемый и фактический SHA без дополнительного Git. Один синтетический тест; без сборки или CI. |
| [#0068](ready/0068-desktop-narrow-table-filter-from-matches.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Уточнение фильтра переиспользует совпадения того же снимка; 8 изолированных тестов, 7 200 сравнений результатов и порядка, без GPUI. |
| [#0069](ready/0069-desktop-reuse-settings-tooltip-text.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Готовый текст подсказки переиспользуется, trim и лимит сохранены; 2 изолированных проверки и замер на заменителе SharedString, без GPUI. |
| [#0070](ready/0070-modules-skip-single-instruction-sort.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Не сортирует пустой или одиночный набор инструкций; 1 целевой тест и побайтовая изолированная сверка, без вызова модели. |
| [#0071](ready/0071-extensions-distinguish-file-diff-states.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Различает отсутствие изменений, недоступный и слишком большой diff. 6 офлайн-тестов, без файлов, HTTP и GUI. |
| [#0072](ready/0072-desktop-show-portable-smoke-scope.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Строка PASS показывает существующий scope; JSON и критерии неизменны. Тест форматирования с заглушкой; реальный smoke и CI не запускались. |
| [#0073](ready/0073-desktop-reuse-rich-text-buffer.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Тот же буфер HTML минует сравнение, равный новый освобождает старый без обновления текста. 4 изолированных теста, без GPUI. |
| [#0074](ready/0074-desktop-format-shortcut-label-once.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Один выходной буфер для подписи сочетания, действия прежние. 11 изолированных тестов; 5000 → 1000 выделений на тысячу одинаковых подписей. |
| [#0075](ready/0075-core-share-markdown-slot-order.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Общий порядок слотов для карты и таблицы. 16 тестов, 3076 побайтовых сравнений, совместим с #0041. |
| [#0076](ready/0076-modules-borrow-unchanged-display-text.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Нет полной временной копии при отсутствии блока для удаления; правила очистки прежние. 2 офлайн-теста и 14 сравнений. |
| [#0077](ready/0077-extensions-tps-partial-model-label.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Подпись TPS без лишней косой черты на неполных данных; расчёт прежний. 8 изолированных проверок. |
| [#0078](ready/0078-desktop-sync-native-benchmark-case-report.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Индивидуальный отчёт и сводка используют одну запись с метаданными сценария. 17 чистых тестов, реальный бенчмарк не запускался. |
| [#0079](ready/0079-desktop-defer-module-card-export-rows.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Свёрнутые карточки не готовят строки, раскрытые не строят два промежуточных списка; 16 380 изолированных сравнений. |
| [#0080](ready/0080-desktop-retain-active-tab-tuple.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Пара индекс/ID вместо нового ключа активной вкладки на кадре; 36 980 изолированных сравнений; без нативного окна. |
| [#0081](ready/0081-core-move-provider-option-strings.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` после #0003 | Готовые ID и имена переносятся в DTO; четыре побайтовых сравнения; 321 → 193 обращения к аллокатору на 64 строках. Требует #0003. |
| [#0082](ready/0082-modules-reuse-static-form-defaults.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Форма использует те же константные дефолты напрямую; 720 байт JSON совпали, 14 → 11 аллокаций в изоляции. |
| [#0083](ready/0083-extensions-show-unknown-git-commit-time.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Граф, инспектор и вкладка показывают неизвестное время без даты эпохи; 10 инертных проверок, без GUI. |
| [#0084](ready/0084-desktop-analyze-verified-screenshot-bytes.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Цветовые области считаются по тем же PNG-байтам, для которых сверена SHA. 34 → 17 чтений на 17 синтетических PNG, данные и отказ при плохой SHA прежние; без GPU/CI. |
| [#0085](ready/0085-desktop-defer-hidden-settings-navigation.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | При поиске не строит скрытую навигацию и метки изменений. 1152 изолированных сравнений, без GPUI. |
| [#0086](ready/0086-desktop-borrow-split-child-count.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Не копирует размеры ради числа панелей. 46 080 одинаковых изолированных переходов; без окна. |
| [#0087](ready/0087-core-write-repl-summary-directly.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Пишет списки прямо в итоговые строки заголовка. 4 теста и 267 побайтовых сравнений, без запуска CLI. |
| [#0088](ready/0088-modules-share-display-string-slot-check.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Одна проверка вместо пяти при переносе строк в JSON истории. 6 штатных тестов в изоляции, 9 форм слота; с #0034 в обоих порядках. |
| [#0089](ready/0089-extensions-distinguish-context-headroom.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Подпись отличает место до автокомпакта от всех свободных токенов. 3 теста и совместимость с #0013 в обоих порядках. |
| [#0090](ready/0090-desktop-check-terminal-benchmark-result-identity.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Отбрасывает результаты другого движка или размера. Новый целевой тест прошёл; старый тест жизненного цикла одинаково падает до и после в облачном окружении. Реальные движки не запускались. |
| [#0091](ready/0091-desktop-move-profile-descriptors-into-picker.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Описания профилей передаются без глубоких копий. 2 изолированных теста и 5461 случай; без GPUI. |
| [#0092](ready/0092-desktop-share-tab-status-snapshot.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Подсказка и значок вкладки делят один снимок. 308 изолированных сравнений; без GUI. |
| [#0093](ready/0093-core-write-eval-report-directly.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Отчёт пишется в итоговый буфер. 128 побайтовых сравнений; на 1024 путях пик ниже, но суммарный объём выделений выше; без запуска CLI. |
| [#0094](ready/0094-extensions-rebase-model-catalog-fallback.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Замена #0001 и #0005 на текущей базе, не применять поверх них. 25 офлайн-тестов и 26 со стеком #0039; без Desktop и сети. |
| [#0095](ready/0095-desktop-project-extension-tool-rows-once.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Статус зависимости и наличие строки настроек используют один lookup. 512 изолированных совпадений; без GUI. |
| [#0096](ready/0096-desktop-use-panel-catalog-snapshot.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Кнопки боковой панели используют уже выбранный снимок каталога. 160 случаев и проверка смены снимка; без GUI. |
| [#0097](ready/0097-core-index-only-unsettled-analysis-turns.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Индекс /analysis хранит только незавершённые ходы. 11 совпадений, три контроля валидатора, 16384 → 16 записей на стенде; без HTTP. |
| [#0098](ready/0098-modules-catalog-category-from-export.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Категория одиночного известного экспорта не зависит от папки реализации. 9 тестов, текущий JSON всех 20 пакетов побайтно прежний; без сборки. |
| [#0099](ready/0099-extensions-share-mode-option-label.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Одна подпись для бейджа и меню: имя либо объявленное значение. 6 офлайн-тестов; действия не менялись. |

[Сверка ревизий Core в релизе и тестах Modules](reports/wave16-release-core-revision-boundary.md): исходники хоста и отдельно компилируемые зависимости модулей используют разные закреплённые ревизии. Сверка по манифестам и исходникам, не результат сборки.
| [#0100](ready/0100-desktop-keep-appearance-binding-window-owned.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Привязку оформления показывает только владелец в окне; общий fallback профиля остаётся. 432 изолированных сценария. |
| [#0101](ready/0101-desktop-share-badge-appearance-snapshot.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Вид и обёртка значка делят снимок каталога. 160 случаев и смена каталога на стенде; без GUI. |
| [#0102](ready/0102-core-share-conversation-view-producer.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Одна версия Core в DTO активного и сохранённого диалога. 6 побайтовых сравнений и контроль смены версии; без HTTP. |
| [#0103](ready/0103-modules-read-package-description-from-manifest.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` после #0098 | 20 описаний из центральной таблицы переехали в манифесты; JSON и lock прежние; 11 тестов каталога и 20 упаковочных с моками. Требует #0098. |
| [#0104](ready/0104-extensions-validate-cache-value-for-display.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` после #0019 | Число токенов из кэша и доля используют одно правило отображения. 8 тестов, стоимость прежняя на 2592 сравнениях. Требует #0019. |

[Продолжение проверки наложения #0095–#0099](reports/wave17-ready-0095-0099-check.md): 5 из 5 применились поверх ранее проверенных 87, всего 92 к этому рубежу. #0100–#0104 имеют отдельные целевые проверки; для #0103 сначала примените #0098, для #0104 — #0019.
| [#0105](ready/0105-desktop-show-catalog-inventory-version.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Карточка показывает известную установленную версию, даже если та пришла из инвентаря. 2 проверки, 60 вариантов; решений об обновлении не меняет. |
| [#0106](ready/0106-desktop-load-panel-title-only-while-waiting.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Готовая панель не читает заголовок экрана загрузки. 448 изолированных сравнений; без GUI. |
| [#0107](ready/0107-core-share-session-activity-projection.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Снимок активности и событие используют одно чтение для проекции. 45 совпадений и контроль дрейфа на стенде; без HTTP. |
| [#0108](ready/0108-extensions-show-only-known-quota-observation-time.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Неизвестное время снимка больше не превращается в дату эпохи. 12 офлайн-тестов, 13 с #0048; без GUI. |

[Проверка описания модуля от Cargo до каталога Desktop](reports/wave18-catalog-description-desktop-check.md): после одной правки описания старый индекс не проходит `--check`. После `--write` настоящий читатель индекса Desktop, собранный изолированно с кэшированными зависимостями, видит изменившееся описание и те же остальные поля. Сборка Desktop и установка модуля не проверялись.
| [#0109](ready/0109-desktop-inherit-agent-font-in-user-preview.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Превью пользовательского текста использует тот же наследуемый шрифт, что чат. 2 теста и 108 вариантов, без GUI. |
| [#0110](ready/0110-desktop-borrow-static-terminal-status.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Постоянный текст статуса не форматируется заново. 144 сравнения в изоляции; без PTY/GUI. |
| [#0111](ready/0111-core-share-git-commit-time-decoding.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Общий разбор времени коммита и шаблон полей автора; 42 совпадения JSON и ошибок, аргументы прежние, Git не запускался. |
| [#0112](ready/0112-extensions-label-blank-plan-step.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Принятые шаги без текста получают подпись. 13 тестов, #0054 совместим в обоих порядках, без запуска инструмента. |

[Проверка наложения #0100–#0108](reports/wave19-ready-0100-0108-check.md): все девять применились поверх 92 ранее проверенных. До #0108 включительно получается 101 из 104 файлов; откат восстановил байты и права. Для #0109–#0112 пока отдельные проверки, полная сборка не запускалась.
| [#0113](ready/0113-desktop-show-current-scale-shortcuts.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Подсказка масштаба читает текущие сочетания, а не заводские. 2 теста и 27 вариантов; назначения прежние. |
| [#0114](ready/0114-desktop-reuse-window-title-projection.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Заголовок окна использует общую проекцию названия и не соединяет неизменившиеся части. 1200 изолированных сравнений. |
| [#0115](ready/0115-modules-clarify-context-per-file-budget.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Текст лимита на файл отличается по профилю, реальные лимиты прежние. 4 проверки, вместе с #0032 одинаковое дерево в обоих порядках. |
| [#0116](ready/0116-extensions-inherit-mermaid-aliased-current-color.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Переменная в свойстве color, раскрытая в currentColor, наследует цвет родителя. 14 тестов и 11 сравнений; без воркера; без изменения CSS-каскада. |

[Проверка отдельного крейта proteus-diff](reports/wave20-native-diff-crate-check.md): 15 штатных тестов на неизменённых исходниках Desktop с отдельным офлайн-lock. Это не сборка полного Desktop и не тест всего стека.
| [#0117](ready/0117-modules-preserve-literal-final-response.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Single Loop и финальный обзор отличают буквальное сообщение от отсутствия текста. 38 тестов и 12 синтетических трасс с FakeHost, без реального Core/провайдеров. |
| [#0118](ready/0118-desktop-expose-reorder-row-accessible-name.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | У фокусируемой строки есть имя для средств доступности; Delete объявляется только при поддержке. 2 изолированных теста и 32 варианта, без диктора. |
| [#0119](ready/0119-desktop-retain-sent-image-placeholder-name.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Подсказка изображения сохраняет имя при загрузке/вытеснении. 90 проекций, без чтения изображений и GUI. |
| [#0120](ready/0120-core-clarify-absent-context-usage-diagnostic.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Сообщает только об отсутствии расхода токенов, не ошибочно об отсутствии иной телеметрии. 128 проекций, без HTTP. |
| [#0121](ready/0121-extensions-normalize-owned-markdown-fence-language.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | ASCII-нормализация в готовой строке блока Markdown. 63 теста, 65 с #0028/#0060; без GUI. |

[Проверка наложения #0109–#0116](reports/wave21-ready-0109-0116-check.md): все восемь применились поверх предыдущего 101. Итого 109 из 112 на этом рубеже; для #0117–#0121 пока целевые проверки. Полной сборки не было.
| [#0122](ready/0122-desktop-show-explicit-window-default-only.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` после #0100 | Старый вид текущего окна не выдаётся за сохранённый дефолт новых окон. 2 теста и 972 сценария; требует #0100. |
| [#0123](ready/0123-desktop-respect-selection-in-activity-caption.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Выбранный пункт не получает чужую подсказку. 245 инертных сценариев, без GUI. |
| [#0124](ready/0124-modules-reuse-diagnostic-render-values.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Подписи диагностики не выделяются заранее, обрезка отчёта работает в его буфере. 9 тестов и 300 сравнений; без Rust Analyzer. |
| [#0125](ready/0125-extensions-borrow-lowercase-preview-suffix.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Подсветка заимствует готовое расширение в нижнем ASCII-регистре. 4 теста и 2541 сравнение, без чтения файлов. |
| [#0126](ready/0126-core-share-tool-diagnostic-label.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` после #0046 | Один приватный форматтер диагностических подписей для CLI/настроек/топологии. 25 изолированных сравнений, правила прежние; требует #0046. |

[Проверка наложения #0117–#0121](reports/wave22-ready-0117-0121-check.md): все пять применились поверх 109, итого 114 из 117 на этом рубеже. Для #0122 нужен #0100, для #0126 — #0046. #0126 отдельно проверен на копии накопленной серии Core. Полная сборка не запускалась.
| [#0127](ready/0127-desktop-search-readonly-role-model.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Поиск находит видимые ID и провайдеров ролей только для чтения. 2 теста и 264 случая. С #0128/#0085 все шесть порядков дают одно дерево. |
| [#0128](ready/0128-desktop-use-extension-search-snapshot.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Название, описание и иконка результата из одного снимка; 832 сравнения, без GPUI. С #0127/#0085 проверены все порядки. |
| [#0129](ready/0129-core-count-reported-local-calls-from-names.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Счётчик локальных вызовов в диагностическом отчёте берётся из того же списка имён. 49 побайтовых совпадений; replay не запускался и не менялся. |
| [#0130](ready/0130-modules-use-typed-plan-schema-statuses.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Допустимые статусы в описании update_plan берутся из Rust-типа, JSON побайтно прежний; 15 проверок. Без изменения подсказки и валидации. |
| [#0131](ready/0131-extensions-clarify-unfiltered-tps-caption.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Подпись TPS не обещает замер выбранной модели без фильтра. 9 тестов, 10 вместе с #0077; без HTTP. |

[Сверка #0122–#0126](reports/wave23-ready-0122-0126-check.md): пять патчей легли поверх 114; всего 119 из 122 до #0126. У #0122 и #0126 подтверждены обязательные предшественники #0100 и #0046 соответственно. Новые #0127–#0131 проверены отдельно; полная сборка не запускалась.
| [#0132](ready/0132-extensions-label-usage-scope-as-one-session.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` после #0019 | Сессия указана как единица отчёта, без дочерних; суммы прежние. 8 офлайн-тестов; требует #0019, 9 тестов с #0104. |
| [#0133](ready/0133-desktop-show-missing-required-group.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Обязательная группа без значения получает штатную подсказку. 2 теста и 192 сценария; валидация прежняя. |
| [#0134](ready/0134-desktop-use-fallback-for-blank-activity-label.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Пробельная подпись уступает известному имени расширения. 162 проверки, без GUI. |
| [#0135](ready/0135-core-share-usage-snapshot-metadata.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Две формы снимка расхода используют одинаковые метаданные, история и суммы прежние. 192 сценария побайтового паритета с двумя способами владения. |
| [#0136](ready/0136-modules-identify-plugin-in-skill-warning.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Существующее предупреждение указывает ID плагина, без новых путей. 12 синтетических сообщений, без обхода каталогов. |

[Проверка совместной работы поиска #0127 и #0128](reports/wave24-search-projections-0127-0128.md): оба порядка поверх #0085 дали те же файлы; четыре инертных теста подтвердили совместный результат. Это не очередная проверка всего набора.
| [#0137](ready/0137-desktop-show-selected-tag-schema-title.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Выбранный пункт показывает название схемы, хранимый ID прежний; 2 проверки и 45 вариантов. |
| [#0138](ready/0138-desktop-skip-blank-cell-tooltip-parts.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Подсказки ячеек пропускают пустые поля, без лишних разделителей. 648 сценариев, без GUI. |
| [#0139](ready/0139-core-distinguish-tool-warning-owners.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` после #0046 | Неоднозначное предупреждение различает владельцев инструментов; правила и данные прежние, 14 сценариев. Требует #0046, совместим с #0126. |
| [#0140](ready/0140-modules-clarify-output-budget-help.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Подсказка лимита описывает именно текстовый вывод; исполнение не менялось, 7 проверок. |
| [#0141](ready/0141-extensions-name-detached-git-commit.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` после #0066 | Detached HEAD отображается как Commit, не как Branch. 3 теста и 216 сравнений; требует #0066, без Git/GUI. |

[Сверка #0127–#0136](reports/wave25-ready-0127-0136-check.md): все десять легли поверх 119. Всего 129 из 132 до #0136; подтверждён порядок #0019 перед #0132. Для следующих #0139 и #0141 нужны #0046 и #0066 соответственно. Полная сборка не запускалась.
| [#0142](ready/0142-desktop-distinguish-missing-role-model.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Недоступный явно выбранный пресет роли не выглядит как наследование. 2 теста и 432 варианта, совместим с #0127. |
| [#0143](ready/0143-desktop-share-displayed-project-chat-count.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Карточка проекта и список считают одни и те же чаты. 204 изолированных случая, без GUI. |
| [#0144](ready/0144-core-distinguish-init-preset-label.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Сообщение init отличает пресет от имени профиля. 12 проверок; конфиги прежние, CLI не запускался. |
| [#0145](ready/0145-modules-clarify-hot-tool-budget-help.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Подсказка называет базовый бюджет, не жёсткий потолок. 7 тестов; при совместном применении сначала #0082. |
| [#0146](ready/0146-extensions-clarify-unmeasured-context-hint.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Нет обещания индикатора, если неизвестен расход или размер окна. 5 инертных тестов в стеке #0013/#0089. |
| [#0147](ready/0147-desktop-defer-release-debug-fixture.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Тесты метаданных релиза не строят ELF-фикстуру зря. 17 тестов до/после с инертными копиями, без сборки Desktop. |
| [#0148](ready/0148-desktop-distinguish-missing-model-in-menus.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` после #0142 | Оба меню отличают отсутствующий явный пресет от наследования. 2 теста и 1728 изолированных случаев. После #0142, совместим с #0127. |
| [#0149](ready/0149-desktop-separate-client-and-catalog-status.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Карточка не подменяет живое состояние клиента сведениями каталога. 180 синтетических сценариев; без GUI. |
| [#0150](ready/0150-core-doctor-avoid-promising-defaults.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Диагностика недоступного конфига не обещает подстановку дефолта. 11 сценариев, загрузка прежняя. |
| [#0151](ready/0151-modules-git-avoid-false-clean-timeout-output.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Пустой результат после таймаута не утверждает отсутствие изменений. 48 сравнений, статус и ошибка прежние, Git не запускался. |
| [#0152](ready/0152-extensions-distinguish-complete-empty-file-list.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | Неполный список Files не выдаётся за пустую папку. 34 офлайн-теста, 35 в стеке #0036/#0071/#0125; без HTTP. |

[Сверка #0137–#0147](reports/wave27-ready-0137-0147-check.md): все 11 легли поверх 129. Всего 140 из 143 до #0147; подтверждён порядок #0139 после #0046, #0141 после #0066 и совместимость #0145 после #0082. #0148–#0152 проверены отдельно, #0148 требует #0142. Полная сборка не запускалась.
| [#0153](ready/0153-desktop-show-owning-mcp-draft-error.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Карточка MCP показывает уже существующую ошибку своей формы. 2 теста и 5120 сравнений, сохранение и проверка прежние. |
| [#0154](ready/0154-desktop-use-disambiguated-workspace-picker-labels.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Выбор рабочей папки использует общие различимые подписи недавних проектов. 128 инертных сценариев, пути и действия прежние. |
| [#0155](ready/0155-core-read-export-descriptions-from-owner.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Два читателя берут описание у дескриптора экспорта, не через приватный DTO запуска. 1296 побайтовых сравнений, проверены пересечения; без полного Core. |
| [#0156](ready/0156-modules-reference-existing-code-mode-form-defaults.patch) | Modules `6b19a3db78afaacb778c90e023cb818f0a28f121` | Схема формы читает пять существующих значений из одного места; 1771 байт JSON совпал, исполнение не менялось. Две чистые проверки. |
| [#0157](ready/0157-extensions-sdk-move-status-label-strings.patch) | Extensions `3b1141183d29c7ba24ef91b8a4daff7e73023c25` | SDK переносит готовые строки подписей загрузки и пустого состояния. 11 тестов, порядок/форма JSON прежние. |

[Проверка #0127, #0142 и #0148 вместе](reports/wave28-model-search-and-dangling-menu.md): #0148 проверен после #0142 на накопленной Desktop-серии с #0127; два изолированных сценария подтвердили поиск ролей и отображение отсутствующего пресета. Без запуска окна.
| [#0158](ready/0158-desktop-distinguish-unconfirmed-empty-skills.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Пустой список навыков отличается от неподтверждённого ответа каталогов. 512 сравнений, статусы инструкций прежние. |
| [#0159](ready/0159-desktop-show-session-search-still-loading.patch) | Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366` | Строка поиска не сообщает об отсутствии совпадений пока подгружается страница. 128 проверок, #0143 совместим в обоих порядках. |
| [#0160](ready/0160-core-format-mermaid-ids-at-output.patch) | Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` | Числовые ID Mermaid форматируются только при записи. 6 тестов и 1280 побайтовых сравнений; 35% меньше вызовов аллокатора на синтетическом графе, не RAM интерфейса. |

[Сверка #0148–#0157](reports/wave29-ready-0148-0157-check.md): все десять легли поверх 140. Всего 150 из 153 до #0157 с тремя историческими исключениями; откат побайтный. Подтверждены порядок #0148 после #0142 и совместимость #0155 со стеком #0046/#0126/#0139. Полной сборки серии не было.
| #0161 | Desktop | [Сохраняет отметку об обрезанной строке в превью инструмента](ready/0161-desktop-tool-preview-partial-line-marker.patch). Новый базовый коммит: `f4c129e9`; на прежнюю базу не накладывать. Шесть изолированных тестов; Git apply/reverse; GUI и полная сборка не запускались. |

### Сверка с новыми main

Из 156 прежних файлов патчей 124 уже отражены в интеграциях, 29 ещё не вошли, 3 исторические. Сверка содержимого, а не список оригинальных коммитов. Перед применением ориентируйтесь на списки в отчётах: [Desktop](reports/wave30-desktop-reconcile.md), [Core](reports/wave30-core-reconcile.md), [Modules](reports/wave30-modules-reconcile.md), [Extensions](reports/wave30-extensions-reconcile.md). С #0161 патчи на новых базах: Desktop `f4c129e9`, Core `0cfcafd8`, Modules `34051698`, Extensions `9b9334bd`; в эту статистику они не входят.

[Пины Portable](reports/wave30-portable-pins.md): штатная сборка Desktop `f4c129e9` по-прежнему закрепляет прежние Core, Modules и Extensions. Новые main и состав готовой сборки надо проверять отдельно.
| #0162 | Desktop | [Патч](ready/0162-desktop-rebuild-provider-model-buffers.patch): Сбрасывает поля и старую ошибку бюджета только у агента, сменившего провайдера. RED/GREEN на изолированном тесте; с 13 ожидающими правками одинаковое дерево. |
| #0163 | Core | [Патч](ready/0163-core-share-transcript-reset-predicate.patch): Одно правило сброса видимой истории для чтения и отрисовки. 43 275 синтетических последовательностей; проверено с шестью ожидающими правками. |
| #0164 | Desktop | [Патч](ready/0164-desktop-scroller-shares-frame-anchors.patch): Два чтения якоря вместо пяти в неподвижном кадре; 36 864 синтетических трёхкадровых сценария совпали. FPS не измерялся. |
| #0165 | Extensions | [Патч](ready/0165-extensions-preserve-files-document-highlight.patch): Переключение папки не стирает подсветку открытого файла. 35/35 офлайн, вместе с #0152 — 36/36. |
| #0166 | Modules | [Патч](ready/0166-modules-opencode-label-fallback.patch): Пустое имя модели JS OpenCode заменяется ID, как в Rust. 3/3 Node, 324 синтетических сравнения. |
| #0167 | Desktop | [Патч](ready/0167-desktop-clarify-portable-pin-scope.patch): Подсказки `--pinned` явно различают три закреплённых компонента и текущий Desktop. 36/36 тестов; пины не изменены. |
| #0168 | Desktop | [Патч](ready/0168-desktop-clear-unresolved-model-choice.patch): «Не выбрано» и «Наследовать» очищают ссылку на исчезнувшую модель. 5/5 изолированных тестов; совместимо с #0162. |
| #0169 | Core | [Патч](ready/0169-core-keep-one-catalog-preview-candidate.patch): У превью остаётся один вариант заголовка. 19/19 тестов и 66 969 совпавших сценариев; не замер ОЗУ приложения. |
| #0170 | Desktop | [Патч](ready/0170-desktop-thread-visibility-uses-current-row-index.patch): Видимость и нижняя подпись используют позицию в текущем фрагменте истории. 86 016 сравнений; отдельно проверен устаревший индекс. |
| #0171 | Extensions | [Патч](ready/0171-extensions-model-preview-per-view.patch): Демо выбора модели хранит состояние по окнам, обычный селектор не меняется. 27/27 офлайн. |
| #0172 | Desktop | [Патч](ready/0172-desktop-retain-hook-sdk-source-on-partial-update.patch): Манифест сохраняет фактическую ревизию hook SDK, даже когда обновили только Core. 38/38 отдельно и с #0167. |
| #0173 | Desktop | [Патч](ready/0173-desktop-preserve-sibling-mcp-editors.patch): Удаление MCP-записи сохраняет черновики соседних. 2/2 изолированных теста. |
| #0174 | Core | [Патч](ready/0174-core-move-owned-latest-usage-model.patch): В сводке расхода одноразовый снимок отдаёт две строки без копирования. 3/3 теста и 2 925 сравнений. |
| #0175 | Desktop | [Патч](ready/0175-desktop-remeasure-retained-leading-chat-row.patch): Перемеряет высоту строки, у которой поменялся верхний отступ при подгрузке. 19 800 сценариев. |
| #0176 | Extensions | [Патч](ready/0176-extensions-plan-cache-accepted-update.patch): Текущий план и кэш смотрят на последнее принятое обновление. 22/22 офлайн. |
| #0177 | Modules | [Патч](ready/0177-modules-share-usable-catalog-label.patch): Codex и Rust OpenCode Go используют одно правило подписи модели. 4/4 теста и 144 сравнения. |
| #0178 | Desktop | [Патч](ready/0178-desktop-test-allocate-ready-base-on-demand.patch): Тест создаёт готовую базу только там, где она нужна; затем `--full` проверяется без неё. 44/44; значимого ускорения не видно. |
| #0179 | Desktop | [Патч](ready/0179-desktop-show-profile-navigation-guard.patch): Показывает предупреждение о несохранённом профиле также во внешнем виде и расширениях. 3/3 изолированных теста. |
| #0180 | Core | [Патч](ready/0180-core-use-known-session-list-update-time.patch): Обновление списка не подменяет время изменения чата временем опроса. 2/2, 80 сравнений. |
| #0181 | Desktop | [Патч](ready/0181-desktop-markdown-hide-obsolete-render-line.patch): Скрывает устаревший Markdown при замене исходного текста; сохраняет готовый префикс при дописывании. 3/3, 1 600 сценариев. |
| #0182 | Extensions | [Патч](ready/0182-extensions-git-commit-tree-folder-ids.patch): ID папок в дереве коммита не совпадают с путями файлов. 6/6 офлайн. |
| #0183 | Modules | [Патч](ready/0183-modules-context-search-parameter-help.patch): Подсказка описывает фактический лимит результатов для каждого профиля. 4/4; поведение не менялось. |
| #0184 | Desktop | [Патч](ready/0184-desktop-test-check-exact-workspace-flag.patch): Проверяется точный флаг `--choose-workspace`; подмена теперь выявляется. 2/2; код лаунчера без изменений. |
| #0185 | Desktop | [Патч](ready/0185-desktop-drop-removed-catalog-selection.patch): Убирает выбор и детали записи, исчезнувшей после успешного обновления её источника. 3/3. |
| #0186 | Core | [Патч](ready/0186-core-ignore-fully-covered-reasoning-delta.patch): Полученный повтор не возвращает завершённую строку в состояние стриминга. 2/2. |
| #0187 | Desktop | [Патч](ready/0187-desktop-codex-footer-requires-unclipped-tail.patch): На обрезанной границе истории Codex нет ложного времени завершения и копирования ответа. 320 сценариев, совместимо с #0170. |
| #0188 | Modules | [Патч](ready/0188-modules-context-summary-retained-chunks.patch): Сводка различает настроенные источники и фактически оставленные фрагменты. 2/2, 72 сравнения; меняется только summary. |

[План сверки к 200 файлам](reports/wave35-checkpoint-200-plan.md) фиксирует базу на #0184 и отличает продуктовые, упаковочные и тестовые патчи. [Документация JSON Render](docs/wave35-json-render-svg-viewport-guide.patch) объясняет размер области SVG без изменения кода; в ready не посчитана.


### Совместная проверка до #0188

Все 57 ожидающих патчей логично разделены на четыре независимые серии; каждая наложилась на свою точную базу и откатилась побайтно и по правам файлов. [Desktop 28](reports/wave36-desktop-pending-stack.md), [Core 11](reports/wave36-core-stack-check.md), [Modules 9](reports/wave36-modules-stack-check.md), [Extensions 9](reports/wave36-extensions-stack-check.md). Отдельно: [совместное поведение пяти правок чата](reports/wave36-client-visible-review.md) и [план Portable с четырьмя свежими исходниками](reports/wave36-four-source-portable-candidate.md), без патчей Dot и без изменения Rust-зависимостей. Полная сборка, smoke и нативный GUI не запускались.
| #0189 | Desktop | [Патч](ready/0189-desktop-keep-project-chooser-agent.patch): Открытие проекта сохраняет агента, выбранного до загрузки списка чатов. 5/5 изолированных тестов. |
| #0190 | Desktop | [Патч](ready/0190-desktop-selectable-text-refresh-owned-copy.patch): Копирование полностью выделенной строки с прежним ID берёт текущий текст. 3/3, 432 сценария. |
| #0191 | Modules | [Патч](ready/0191-modules-tool-selection-always-include-help.patch): Уточняет действие настройки «Всегда доступные», не меняя правила отбора. 3/3; совместимо с #0145. |

[Проверка офлайн-стенда](reports/wave37-offline-portable-feasibility.md): обязательных зависимостей для полного Portable здесь не хватает, семь целевых тестов JS SDK прошли.
| #0192 | Desktop | [Патч](ready/0192-desktop-show-reset-for-explicit-badge-place.patch): Позволяет убрать ручное расположение, даже если оно совпадает с умолчанием расширения. 4/4. |
| #0193 | Desktop | [Патч](ready/0193-desktop-readonly-show-active-tail-read.patch): При повторном чтении показывает активную загрузку, не старую ошибку. 2/2, 192 сценария. |
| #0194 | Extensions | [Патч](ready/0194-extensions-quota-positive-remainder-label.patch): Положительный остаток меньше 0,1% не выглядит как исчерпанная квота. 13 офлайн-тестов и три проверки отображения. |
| #0195 | Modules | [Патч](ready/0195-modules-fake-advertise-instance-streaming.patch): Тестовый Fake с включёнными дельтами объявляет стриминг; проверены четыре режима. |
| #0196 | Desktop | [Патч](ready/0196-desktop-log-modules-hook-sdk-phase.patch): Отметка начала упаковки hook SDK отличает этот сбой от сборки воркеров. 45/45 отдельно, 82/82 с предыдущими правками. |
| #0197 | Desktop | [Патч](ready/0197-desktop-ignore-stale-theme-open.patch): Запоздавший диалог не затирает свежую тему. 4/4. |
| #0198 | Core | [Патч](ready/0198-core-require-hosted-page-completion-for-result.patch): Карточка не выдаёт незавершённое действие за успех. 2/2. |
| #0199 | Desktop | [Патч](ready/0199-desktop-sent-attachment-occurrence-owns-visual-state.patch): Одинаковые вложения не делят состояние наведения и анимации. 2/2, 1 280 сценариев. |
| #0200 | Extensions | [Патч](ready/0200-extensions-context-unknown-window-map-caption.patch): При неизвестном размере окна карта явно показывает только занятые токены. 4/4. |
| #0201 | Modules | [Патч](ready/0201-modules-memory-empty-recall-label.patch): Пустой результат поиска не объявляет всё хранилище пустым. 2/2. |
| #0202 | Desktop | [Патч](ready/0202-desktop-test-shortcut-icon-roundtrip.patch): Тест проверяет копирование SVG ярлыка и удаление вместе с .desktop. 2/2, две мутации пойманы. |
| #0203 | Desktop | [Патч](ready/0203-desktop-cancel-shortcut-recording-on-page-change.patch): Уход со страницы отменяет запись сочетания. 3/3, совместимо с #0179. |
| #0204 | Core | [Патч](ready/0204-core-show-live-model-in-topology.patch): Диагностика живой сессии показывает выбранную модель вместо имени из профиля. 3/3, совместимо с 12 ожидающими. |
| #0205 | Desktop | [Патч](ready/0205-desktop-sidebar-keyboard-highlight-uses-current-filter.patch): Подсветка клавиатурного фокуса использует текущий отфильтрованный список. 2/2, 12 800 переходов. |
| #0206 | Extensions | [Патч](ready/0206-extensions-usage-refresh-generated-catalog.patch): После #0132 обновляет сгенерированный индекс Usage из манифеста. Обязательно применять после #0132; проверка каталога и 4/4 теста. |

[Сверка 198 файлов перед рубежом](reports/wave40-ready-198-checkpoint.md) фиксирует базу на #0202. После #0206 в ready 202 файла. 57 ожидающих суммарно проверены до #0188; новый хвост прошёл целевые проверки, совместное наложение полного остатка ещё не подтверждено.


### Рубеж 200 файлов: совместная проверка до #0206

[Реестр](reports/wave41-ready-202-checkpoint.md): 202 файла, из 199 актуальных 177 продуктовых, 13 упаковка/релиз/каталог, 9 тесты или замеры. 124 отражены в main, 3 исторические. Все 75 оставшихся теперь проверены совместным наложением и побайтным откатом: [Desktop 38](reports/wave41-desktop-200-stack.md), [Core 13](reports/wave41-core-stack-check.md), [Modules 12](reports/wave41-modules-200-checkpoint.md), [Extensions 12](reports/wave41-extensions-checkpoint-200.md). #0206 после #0132. Отдельно: [пробы взаимодействия Desktop и сценарии smoke](reports/wave41-desktop-interaction-smoke.md). Полного GUI/Portable-прогона не было, ни одна исходная ветка не менялась.
| #0207 | Desktop | [Патч](ready/0207-desktop-ignore-old-catalog-refresh-ticket.patch): Старый ответ удалённого источника не меняет новый каталог. После #0185; 4/4. |
| #0208 | Core | [Патч](ready/0208-core-normalize-unknown-hosted-tool-card-status.patch): Неизвестный статус в карточке нейтрален, исходное значение сохранено. После #0198; 3/3, 36 сочетаний. |
| #0209 | Desktop | [Патч](ready/0209-desktop-tool-card-hide-superseded-patch-diff.patch): Карточка не показывает старый diff после смены параметров. 3/3, 768 сценариев. |
| #0210 | Modules | [Патч](ready/0210-modules-read-many-source-budget-help.patch): Объясняет различие между лимитом исходного текста и общим выводом; числа из констант. Только описание, 2/2. |
| #0211 | Desktop | [Патч](ready/0211-desktop-test-portable-relative-link-relocation.patch): Тест распаковки ловит подмену относительной ссылки обычным файлом. 10/10 на неизменённом упаковщике. |
| #0212 | Desktop | [Патч](ready/0212-desktop-bind-catalog-readme-to-selection.patch): Запоздавший ответ прежнего открытия не заменяет новый README. 4/4, совместимо с #0207. |
| #0213 | Desktop | [Патч](ready/0213-desktop-tool-details-retain-undisplayed-subject.patch): Раскрытая карточка показывает аргумент, если он не отображён отдельно. 3/3, совместимо с #0209. |
| #0214 | Modules | [Патч](ready/0214-modules-form-flag-duplicate-hosted-options.patch): Форма заранее показывает, что повтор опции недопустим; правила не меняются. 3/3 и 21 сравнение. |

Дополнительно: [проверка #0211 поверх 38 патчей Desktop](reports/wave43-desktop-portable-link-stack-check.md) и [записка о глобальной нумерации сносок Markdown](reports/wave43-markdown-footnote-scope.md) без изменения рендера.
| #0215 | Desktop | [Патч](ready/0215-desktop-keep-extension-settings-text-reverts.patch): Возвращение к исходному тексту до подтверждения предыдущей правки не теряется. 4/4. |
| #0216 | Desktop | [Патч](ready/0216-desktop-content-surface-use-source-after-empty-reply.patch): После готового ответа с пустым контейнером показывается исходный текст. 3/3, 1 008 сценариев. |
| #0217 | Modules | [Патч](ready/0217-modules-search-empty-result-label.patch): Пустой ответ поиска не утверждает, что поиск завершился без совпадений. 3/3, 90 сравнений. |
| #0218 | Desktop | [Патч](ready/0218-desktop-test-shortcut-isolate-optional-desktop-tools.patch): Тесты не обращаются к унаследованным утилитам рабочего стола. После #0184 и #0202; 8/8, 7→0 внешних вызовов на стенде. |

[Синтетическая проба сносок и блоков кода](reports/wave44-markdown-footnote-boundaries.md): единый проход парсера подтверждён на четырёх вариантах; производственный рендер и потоковый кэш не менялись.
| #0219 | Desktop | [Патч](ready/0219-desktop-keep-extension-settings-text-across-ack.patch): Запоздавшая отрисовка ответа не стирает свежую правку поля. После #0215; 5/5. |
| #0220 | Core | [Патч](ready/0220-core-keep-validated-paged-catalog-preview.patch): Открытый старый чат сохраняет заголовок из проверенного снимка без нового чтения журнала. 11/11 и 12/12 с #0169. |
| #0221 | Desktop | [Патч](ready/0221-desktop-image-placeholder-distinguish-retry-wait.patch): При повторной загрузке миниатюры показывает значок и имя вместо пустого квадрата. 3/3, 3 200 сценариев. |
| #0222 | Extensions | [Патч](ready/0222-extensions-git-changes-document-partial-scope.patch): Обрезанный Git Diff отмечает неполный список и число загруженных файлов. 14/14 офлайн. |
| #0223 | Modules | [Патч](ready/0223-modules-context-provider-source-help.patch): Подсказка различает ID провайдера и включённые источники Context Pack. После #0183; 5/5 отдельно. |
| #0224 | Desktop | [Патч](ready/0224-desktop-test-launcher-use-fixture-python.patch): Тесты используют свой Python, а не случайный из PATH. После #0218; 18/18. |
| #0225 | Desktop | [Патч](ready/0225-desktop-separate-mcp-advanced-disclosure.patch): Ключи раскрытия строки MCP и её дополнительных параметров больше не пересекаются. 6/6, совместимо с #0153 и #0173. |
| #0226 | Desktop | [Патч](ready/0226-desktop-readonly-explain-archived-retry.patch): Подсказка объясняет, где повторить загрузку истории; условия повтора прежние. После #0193; 2/2. |
| #0227 | Extensions | [Патч](ready/0227-extensions-git-history-ahead-branch-scope.patch): Число коммитов впереди удалённой ветки относится ко всей ветке, не к первым строкам истории. 7/7. |
| #0228 | Modules | [Патч](ready/0228-modules-jsonl-memory-read-line-diagnostic.patch): Ошибка чтения JSONL содержит номер строки и исходную причину. 2/2, 128 сравнений. |
| #0229 | Desktop | [Патч](ready/0229-desktop-test-require-successful-release-smoke.patch): Тест проверяет, что failed smoke не пропускается при совпадении хеша и манифеста. 5/5; проверка релиза прежняя. |
| #0230 | Desktop | [Патч](ready/0230-desktop-keep-settings-checkbox-edits.patch): Быстрые клики по разным флажкам применяются к текущему черновику. 4/4, совместимо с #0133. |
| #0231 | Core | [Патч](ready/0231-core-report-applied-profile-files.patch): Список файлов профиля в /config берётся из снимка применённой конфигурации. 2/2. |
| #0232 | Desktop | [Патч](ready/0232-desktop-label-saved-history-before-snapshot.patch): Подписывает сохранённую историю, пока нет первого серверного снимка. 2/2. |
| #0233 | Extensions | [Патч](ready/0233-extensions-context-map-mark-estimated-categories.patch): Карта помечает оценочные данные, не меняя итог провайдера. 4/4, 5/5 с #0146 и #0200. |
| #0234 | Modules | [Патч](ready/0234-modules-sqlite-recall-result-diagnostic.patch): Различает ошибку разбора ответа и ошибку чтения базы. 2/2 и 96 точных сравнений. |
| #0235 | Desktop | [Патч](ready/0235-desktop-test-core-offline-cli-failure.patch): Ловит неверный код успеха после сбоя Cargo и проверяет отсутствие новой поставки. 45/45, 46/46 в группе. |
| #0236 | Core | [Патч](ready/0236-core-pin-git-history-page-to-observed-head.patch): Обычная история Git читается от HEAD, указанного в ответе. Пара с #0237; 3/3 в тестовом репозитории. |
| #0237 | Extensions | [Патч](ready/0237-extensions-git-branch-history-head-anchor.patch): Продолжает обычную историю только при совпадении HEAD. После #0227, в паре с Core #0236; 35/35. |
| #0238 | Desktop | [Патч](ready/0238-desktop-refresh-passive-settings-group-default.patch): Нетронутое поле подтягивает новое умолчание схемы, не затирая ручной ввод. 4/4. |
| #0239 | Modules | [Патч](ready/0239-modules-prompt-cache-key-blank-help.patch): Подсказка различает обработку пустого ключа кэша в API и Codex. Только текст; 3/3, 36 сравнений. |

[Сверка 12 упаковочных патчей](reports/wave48-desktop-packaging-stack.md): 128/128 тестов, обязательная последовательность #0202 → #0218 → #0224. [Граница заголовка вкладки](reports/wave48-tab-title-check.md) проверена без изменений кода.


### Совместная проверка до #0239

[Реестр 235 файлов](reports/wave49-ready-235-ledger.md): 124 уже отражены, 3 исторические. Все 108 оставшихся точно наложились и откатились на своих базах: [Desktop 56](reports/wave49-desktop-cumulative.md), [Core 17](reports/core-wave49-stack-check.md), [Modules 19](reports/wave49-modules-stack-check.md), [Extensions 16](reports/wave49-extensions-stack-checkpoint.md). [Совместная проба #0236 + #0237](reports/wave49-joined-git-history.md) прошла 9/9 в отдельном Git-репозитории. Это не проверка сетевого API, полного Portable или GUI; основные ветки не менялись.
| #0240 | Desktop | [Патч](ready/0240-desktop-keep-settings-enum-choice-owned.patch): Клик по варианту сверяется с текущей схемой. 6/6, применено поверх 56. |
| #0241 | Core | [Патч](ready/0241-core-distinguish-configured-hooks-in-topology-map.patch): Карта не отрицает настроенную цепочку хуков; альтернативы не дублируют подключённые. 6/6. |
| #0242 | Desktop | [Патч](ready/0242-desktop-sidebar-search-hover-uses-canonical-preview.patch): Наведение в поиске показывает исходное превью, а не обрезанную строку списка. 3/3. |
| #0243 | Modules | [Патч](ready/0243-modules-explain-nonblank-instructions.patch): Подсказка объясняет существующее правило непустого текста. Только описание, 3/3. |

[Штатные локальные тесты представления команд](reports/wave50-standalone-test-coverage.md): 14/14 на 56 патчах Desktop, отрицательный контроль ловит #0213. [Уточнение документации вкладок JSON Render](docs/wave50-json-render-named-tabs-guide.patch) не меняет код.
| #0244 | Desktop | [Патч](ready/0244-desktop-distinguish-connected-context-provider.patch): Бейдж различает подключённого поставщика контекста и выбранного в профиле. 3/3. |
| #0245 | Core | [Патч](ready/0245-core-bind-live-context-telemetry-to-event-sink.patch): Пассивная диагностика живой сессии читает журнал, куда она пишет. 5/5. |
| #0246 | Desktop | [Патч](ready/0246-desktop-tool-card-keep-result-until-current-preview.patch): Карточка сохраняет текущий текст до готовности diff/плана. После #0209; 32/32, совместимо с #0213. |
| #0247 | Extensions | [Патч](ready/0247-extensions-mode-preview-per-view.patch): Каждое окно демо Mode хранит свой выбор. 7/7 офлайн. |
| #0248 | Modules | [Патч](ready/0248-modules-sqlite-memory-empty-path-help.patch): Подсказка SQLite различает пропущенный путь и явно пустой путь временной базы. 2/2; поведение не менялось. |

[Точные штатные тесты выбора модели](reports/wave51-settings-model-tests-offline-blocker.md) не запущены: в офлайн-кэше нет закреплённых версий serde/serde_json. Зависимости не подменялись.
| #0249 | Desktop | [Патч](ready/0249-desktop-keep-picker-pointer-on-live-option.patch): Клик сверяет выбранный вариант с актуальным списком. 4/4. |
| #0250 | Core | [Патч](ready/0250-core-distinguish-unusable-workspace-metadata.patch): doctor различает отсутствующий путь, файл вместо папки и ошибку чтения метаданных. 2/2. |
| #0251 | Desktop | [Патч](ready/0251-desktop-text-selection-reproject-partial-copy-before-paint.patch): Копирование до перерисовки берёт выделенный диапазон, не весь текст. 4/4, совместимо с #0190. |
| #0252 | Extensions | [Патч](ready/0252-extensions-usage-cache-rate-endpoints.patch): Частичное попадание в кэш не округляется до точных 0%/100%. 9/9; 10/10 с #0132. |
| #0253 | Desktop | [Патч](ready/0253-desktop-cache-stage-module-inventory.patch): Переиспользует манифесты и SHA-256 одного ELF в приватном staging. 93/93 со стеком; финальные проверки прежние. |

[Уточнение документации по уплотнению JSONL](docs/wave52-archive-compaction-not-a-backup.patch) отделяет изменение на месте от резервной копии; код хранения не менялся.
| #0254 | Desktop | [Патч](ready/0254-desktop-keep-cleared-visual-default-cleared.patch): Запоздавшая проверка файла не отменяет выбор «Автоматически». 5/5, совместимо с #0197. |
| #0255 | Core | [Патч](ready/0255-core-label-unconfigured-model-slot-in-runtime-diagram.patch): Необязательная модель без выбора помечена «не настроено», а не «отсутствует». 2/2, 32 сравнения. |
| #0256 | Desktop | [Патч](ready/0256-desktop-task-caption-uses-resolved-arguments.patch): Карточка задачи берёт роль и описание из итоговых аргументов. 5/5. |
| #0257 | Extensions | [Патч](ready/0257-extensions-plan-unknown-step-status.patch): Неизвестный статус шага показывается явно вместо «ожидает». 22/22 с #0176. |
| #0258 | Modules | [Патч](ready/0258-modules-journal-version-expected-diagnostic.patch): Сообщение о несовместимом JSONL указывает найденную и поддерживаемую версии. 1/1, пять входов. |

**Связка Core #0245 → [#0259](ready/0259-core-use-explicit-cold-context-log-in-stock-test.patch):** ссылка на удалённый метод в штатном тесте холодного `/context` устранена. На узкой связке штатный тест прошёл 1/1. На [стеке из 22 патчей](reports/wave55-core-full-stack-no-run.md) тестовый бинарник собрался офлайн с Cargo.lock, но тесты на этом стеке не запускались. Историческая телеметрия после смены пути не проверялась.

[Сверка оставшихся ссылок в штатных тестах](reports/wave54-exact-stock-call-sites.md) и [наблюдение об interrupted update_plan](reports/wave54-plan-interrupted-timeline.md). Во втором случае код не менялся: срез требует согласованной правки Core и Extensions.

[Сверка #0253](reports/wave53-module-checksum-footprint.md): 13/13 упаковочных патчей наложились, результат фикстуры и финальные проверки совпали. Это подсчёт логических чтений, не замер скорости сборки.
| #0259 | Core | [Патч](ready/0259-core-use-explicit-cold-context-log-in-stock-test.patch): Штатный тест холодного контекста использует путь из своей конфигурации. Применять после #0245; штатный тест 1/1 `--offline --locked`. |
| #0260 | Desktop | [Патч](ready/0260-desktop-keep-discard-confirm-on-own-settings-form.patch): Старое подтверждение не сбрасывает черновик другой страницы или его новую версию. 4/4. |
| #0261 | Desktop | [Патч](ready/0261-desktop-readonly-tab-title-from-exact-child-catalog.patch): Название сохранённого чата берётся из каталога только при совпадении UUID и пути. 3/3. |
| #0262 | Modules | [Патч](ready/0262-modules-compactor-retry-default-ownership.patch): Форма и код используют общие константы повторов и показывают отдельный серверный предел. 2/2, 16 сценариев. |
| #0263 | Core | [Патч](ready/0263-core-index-only-confirmed-plan-updates.patch): Сохранённый план принимает только успешное обновление; при старом кэше восстанавливает предыдущий. 3 штатных теста; пара с #0264. |
| #0264 | Extensions | [Патч](ready/0264-extensions-plan-interrupted-update-selection.patch): Прерывание возвращает подтверждённый план, running остаётся в предпросмотре. 24/24; после #0176, пара с #0263. |
| #0265 | Desktop | [Патч](ready/0265-desktop-expose-reset-for-invalid-group-input.patch): Ошибочное поле само по себе делает сброс группы доступным. Соседние черновики не меняются; 3/3. |
| #0266 | Desktop | [Патч](ready/0266-desktop-snapshot-do-not-borrow-clock-across-different-attachments.patch): Без подтверждённого ID время переносится лишь при совпадении вложений. 3/3. |
| #0267 | Core | [Патч](ready/0267-core-share-saved-tool-record-presentation-gate.patch): Запрос, результат и резервная запись используют одну проверку видимости. 2/2 изолированных теста, 11 520 сравнений. |
| #0268 | Modules | [Патч](ready/0268-modules-audit-propagate-workspace-enumeration-errors.patch): Аудит не игнорирует ошибки перечисления рабочих папок; обычный список не меняется. 3/3 изолированных проверки. |
| #0269 | Desktop | [Патч](ready/0269-desktop-borrow-model-picker-dedup-keys.patch): Сравнение пресетов не копирует строки. 268 → 76 аллокаций на синтетических 64 пресетах; после #0148. |
| #0270 | Desktop | [Патч](ready/0270-desktop-scroller-one-native-remeasure-for-viewport-and-renderer.patch): Смена ширины и рендерера помечает строки для замера один раз. 768 синтетических сценариев; совместимо с #0164. |

[23 патча Core, четыре штатных теста](reports/wave56-core-full-stack-stock-tests.md): холодный /context и три сценария плана. Новый #0267 в этот прогон не входил. [Core + Extensions, три офлайн-проверки](reports/wave56-plan-paired-offline-probe.md): #0263 и #0264 согласны по прерванному обновлению и успешной очистке. Не запускались вместе как процессы.
| #0271 | Modules | [Патч](ready/0271-modules-compactor-trigger-window-limit-help.patch): Форма и расчёт используют общий предел 90% окна; поведение прежнее. 2/2, 12 306 сравнений; после #0262. |
| #0272 | Desktop | [Патч](ready/0272-desktop-clear-provider-creation-error-on-rename.patch): При исправлении имени пропадает старая ошибка, закрытая форма не меняет новую. 5/5 изолированных тестов. |
| #0273 | Desktop | [Патч](ready/0273-desktop-stream-keep-unchanged-source-and-skip-row-layout.patch): Неизменившийся потоковый текст не перевыделяется и не инвалидирует раскладку строки. 14/14 офлайн. |
| #0274 | Extensions | [Патч](ready/0274-extensions-git-commit-list-statistics-scope.patch): Инспектор коммита показывает неполный список и не подменяет неизвестную статистику нулями. 7/7; совместимость с #0182, 8/8. |
| #0275 | Core | [Исправленный патч](ready/0275-core-keep-verified-history-position-out-of-recovery.patch): Сохраняет стартовый путь и не перечитывает журнал для позиции за границей проверенного снимка. 3/3 штатных теста на точном стеке Core из 25 патчей. |

[Штатные тесты журнала Core](reports/wave57-core-journal-stock-tests.md): 5/5 на точном наборе из 24 патчей через #0267. Новый #0275 в этот прогон не входил.
**#0275 заменён:** используйте файл из текущей ветки, не из `576f9dc`. Накладывайте исправленную версию один раз. [Штатные проверки Core](reports/wave58-core-saved-page-stock-tests.md): три сценария прошли; отсутствие чтения журнала при числовой позиции за концом проверенной истории дополнительно подтверждено отдельным [локальным HTTP-тестом](reports/wave59-core-explicit-history-bound.md).
| #0276 | Desktop | [Патч](ready/0276-desktop-check-settings-owner-once-per-navigation.patch): Владелец настроек определяется раз на переход без копирования страницы. 8/8, 258 сценариев. |
| #0277 | Desktop | [Патч](ready/0277-desktop-thumbnails-share-retained-view-key.patch): Миниатюра и сцена используют один ключ вместо копирования строк. 2/2; совместимо с #0199 и #0221. |
| #0278 | Extensions | [Патч](ready/0278-extensions-markdown-code-widget-own-identity.patch): Идентификатор блока Markdown хранится только в виджете. 66/66; девять точных сравнений JSON. |
| #0279 | Extensions | [Патч](ready/0279-extensions-plan-drafts-require-active-execution.patch): Только активный ход может показывать черновик плана. 25/25; значок и меню 4/4 через stdio; после #0176 → #0264. |
| #0280 | Desktop | [Патч](ready/0280-desktop-mark-pages-with-pending-parameter-errors.patch): Страница отмечает незавершённый неверный ввод, даже если значения совпадают с умолчаниями. 5/5; после #0265. |
| #0281 | Desktop | [Патч](ready/0281-desktop-tool-chain-reuse-visible-member-depth.patch): Видимость и отступ строки инструментов определяются одним обходом родителей. 258 → 129 обходов в примере; 2/2. |
| #0282 | Modules | [Патч](ready/0282-modules-memory-recall-limit-default-metadata.patch): Схема поиска по памяти и разбор используют один лимит по умолчанию; ноль явно означает пустой результат. 2/2. |
| #0283 | Core | [Патч](ready/0283-core-dont-rederive-known-resident-catalogue-preview.patch): Список сессий не сканирует историю ради уже известного или скрытого превью. 3/3 изолированно, 2/2 штатных теста; после #0220. |

[Проверка #0275 на локальном HTTP](reports/wave59-core-explicit-history-bound.md): при позиции за концом проверенной истории ответ прежний, а обращений к журналу 0 с целым индексом и 4 без него.

[Сборка Core с #0283](reports/wave59-core-resident-catalog-stock.md): 2/2 штатных теста каталога на точном наборе из 26 патчей.
| #0284 | Desktop | [Патч](ready/0284-desktop-show-partial-extension-zip-import-result.patch): При смешанном результате импорта ZIP видны и добавленные расширения, и ошибки. 3/3, 25 сценариев. |
| #0285 | Extensions | [Патч](ready/0285-extensions-context-history-estimate-is-not-occupancy.patch): Оценка объёма истории не выдаётся за заполненность окна модели. 5/5, с #0146/#0200/#0233 — 7/7. |
| #0286 | Core | [Патч](ready/0286-core-share-config-builder-model-provider-projection.patch): Выбор активного провайдера вычисляется один раз для двух списков настроек. 2/2 изолированно, 280 равных результатов JSON. |

[Сверка Desktop](reports/wave60-desktop-incremental.md): все 21 новых патча наложились поверх 56 и строго откатились к проверенному рубежу. Не сборка. [Core #0283](reports/wave60-core-published-catalogue-checkpoint.md): четыре дополнительных штатных теста каталога прошли на проверенном наборе из 26 патчей.

[Core с #0286](reports/wave60-core-config-builder-stock.md): сборка точного набора из 27 патчей и 2/2 штатных теста Config Builder.
| #0287 | Desktop | [Патч](ready/0287-desktop-render-lifted-extension-from-current-package.patch): При перетаскивании берётся актуальная карточка расширения, исчезнувший пакет заменяется текстовой подписью. 4/4, совместимо с #0284. |
| #0288 | Desktop | [Патч](ready/0288-desktop-chat-activity-reuse-tail-group-projection.patch): Подпись активности и нижняя строка используют общую группировку хвоста. В примере 3 → 2 группировки; 497 664 равных сценария. |
**Core: кандидат заменён готовым #0289** после штатной проверки. Архивную копию из `candidates` повторно не накладывайте.

[Сверка Extensions](reports/wave61-extensions-stack-checkpoint.md): 24 патча наложились и откатились без изменений исходных файлов; Plan 25/25 и 4/4 stdio, Context 7/7. [Core #0286](reports/wave61-core-published-config-builder-checkpoint.md): опубликованные байты совпали, ещё три штатных теста прошли на проверенном ELF.

**Кандидат, не патч:** один заимствующий валидатор мог бы убрать временную копию каталога OpenCode Go, не дублируя правила. На каталоге из 32 моделей изолированно 567 → 361 аллокация и 51 196 → 40 916 запрошенных байт; это не замер RSS или времени запуска. Для интеграции нужен согласованный Core и новый пин Modules вместо `8b2ad89b`.
| #0289 | Core | [Патч](ready/0289-core-distinguish-dash-module-from-unselected-slot.patch): Идентификатор модуля `"-"` не путается с отсутствием выбора. 2/2 штатных теста; после #0241. |
| #0290 | Desktop | [Патч](ready/0290-desktop-distinguish-unread-extension-tool-status.patch): Пока профиль неизвестен, карточка не называет расширение неподключённым. 3/3. |
| #0291 | Desktop | [Патч](ready/0291-desktop-copy-history-adopt-codex-row-id.patch): При копировании сохранённого хода Codex ID берётся из уже прочитанной строки. 512 → 0 выделений на синтетических двух страницах, 8/8. |
| #0292 | Extensions | [Патч](ready/0292-extensions-sdk-session-picker-project-fallback.patch): Сохранённый чат без превью не выглядит новым или пустым. 3/3, также поверх 24 патчей. |

[Сверка Modules](reports/wave62-modules-stack-check.md): 26/26 применились и откатились до исходных байтов; это проверка исходников, не сборка. [Core #0289](reports/wave62-core-dash-id-stock.md): точный набор из 28 патчей собрался, два штатных теста прошли.
| #0293 | Desktop | [Патч](ready/0293-desktop-build-single-enabled-hook-row-once.patch): Строка единственного включённого хука строится один раз. 3/3. |
| #0294 | Desktop | [Патч](ready/0294-desktop-tool-hint-use-checked-history-row-index.patch): Подсказка инструмента использует проверенный индекс строки; при промахе линейный поиск прежний. 2/2; в примере 50 000 → 1 сравнение. |
| #0295 | Extensions | [Патч](ready/0295-extensions-quota-parse-only-possible-zero-balance.patch): При скрытии нулевого баланса Quota не разбирает заведомо ненулевую строку в число. 13/13 и 28 равных выводов. |
| #0296 | Modules | [Патч](ready/0296-modules-fake-local-delay-response-section.patch): Локальная задержка Fake-модели показана в настройках ответа, а не сети; поведение прежнее. 8/8. |

**#0289 обновлён:** более широкий прогон обнаружил старое ожидание теста, которое скрывало допустимый идентификатор `-`. Исправлена одна строка теста, рабочие файлы прежние. [Все 10 штатных тестов топологии прошли](reports/wave63-core-dash-fixture-corrected-stock.md) на точном Core с 28 патчами. Для новой интеграции берите #0289 из текущей ветки, не из `af6de81`.
| #0297 | Desktop | [Патч](ready/0297-desktop-show-error-on-collapsed-hook-parameters.patch): Свёрнутые параметры хука показывают ошибку только у своей карточки. 3/3. |
| #0298 | Desktop | [Патч](ready/0298-desktop-workspace-skip-owner-search-for-nonchild-chat.patch): Открытие обычного чата не ищет владельца несуществующего дочернего чата. Сценарии выбора области совпали, 2/2. |
| #0299 | Extensions | [Патч](ready/0299-extensions-markdown-defer-absent-inline-slot-storage.patch): Пустой массив слотов Markdown не удерживает память под формулы из неиспользуемых сносок. 66/66; с #0278 — 67/67. |
| #0300 | Modules | [Патч](ready/0300-modules-lsp-hide-blank-text-labels.patch): Текст Rust LSP-диагностики не показывает пустые скобки, структурированные данные прежние. 5/5. |

**Core /usage:** кандидат заменён готовым #0305 с прямым тестом команды. Версию из `candidates` поверх #0305 не накладывайте.
| #0301 | Desktop | [Патч](ready/0301-desktop-reuse-formatted-default-in-parameter-editor.patch): Поле и подсказка делят один форматированный текст умолчания. 1 521 равный вывод; после #0238. |
| #0302 | Desktop | [Патч](ready/0302-desktop-workspace-announce-selected-session-once.patch): Одновременная смена области и чата ставит в очередь одно SessionOpened вместо двух. 3/3 изолированно. |
| #0303 | Extensions | [Патч](ready/0303-extensions-sdk-disambiguate-session-picker-labels.patch): Совпадающие подписи чатов в Usage получают различимые номера, значения и порядок прежние. 4/4; после #0292. |
| #0304 | Modules | [Патч](ready/0304-modules-context-manifest-activation-help.patch): Подсказка файлов проекта объясняет источник manifest и относительные пути. 7/7, с #0183 → #0223 — 11/11. |
| #0305 | Core | [Патч](ready/0305-core-format-text-usage-from-borrowed-snapshot-with-witness.patch): Текстовый /usage форматирует снимок без глубокой копии. Прямой штатный тест без модели и две соседние проверки прошли; заимствованный снимок дополнительно проверен изолированно. |

[Проверка Core #0305](reports/wave65-core-text-usage-stock.md): штатная сборка точного набора из 29 патчей, 3/3. Сохранённый журнал команда не меняла.
| #0306 | Desktop | [Патч](ready/0306-desktop-reuse-effective-settings-snapshot-in-client-rows.patch): «Внешний вид» и «Чат» используют по одному снимку действующих настроек. 2/2; вместо 16 и 9 построений. |
| #0307 | Extensions | [Патч](ready/0307-extensions-git-memoize-encoded-worktree-patch-length.patch): Git запоминает размер уже прочитанного diff и не перечитывает текст для подсчёта JSON. 13/13; с #0222 — 16/16. |
| #0308 | Modules | [Патч](ready/0308-modules-context-byte-budget-overflow-help.patch): Подсказка бюджета контекста предупреждает об ошибке, если не помещаются инструкции. Отбор и формат не менялись. 7/7; со стеком 13/13. |

[Сверка Desktop](reports/wave66-desktop-incremental.md): 88 патчей в точном дереве, последние 11 наложились и откатились поверх 77; отдельно проверены все вызовы #0302. [Сверка Core #0305](reports/wave66-core-published-usage-and-read-cluster.md): опубликованный патч побайтно совпал, ещё 6 штатных тестов прошли без пересборки.

**Core: кандидат заменён готовым #0313** после штатной сборки и проверок. Не накладывайте копию из `candidates` повторно.
| #0309 | Desktop | [Патч](ready/0309-desktop-keep-project-pin-button-intent.patch): «Закрепить» не превращается в «Открепить» при устаревшей карточке. 3/3; совместимо с #0143 → #0159 → #0205. |
| #0310 | Modules | [Патч](ready/0310-modules-read-range-return-single-termination-reason.patch): Текст и метаданные read_file используют одну причину остановки, прежние лимиты и чтения сохранены. 12/12 и 6 240 сценариев. |

[Сверка обновлений Desktop](reports/wave67-layout-events-no-history-copy.md): обновления текста не создают массив истории для расширения автоматически; 2/2 на синтетическом стенде. [План штатного прогона кандидата Core](reports/wave67-core-lazy-catalog-native-gate.md): нужны три проверки каталога; недостаточно места для сборки, кандидат не готов к интеграции.
| #0311 | Desktop | [Патч](ready/0311-desktop-compare-default-shortcuts-without-copying-labels.patch): Сравнение сочетаний с умолчаниями не копирует строки. 12/12, 42 → 0 аллокаций в примере на 20 команд. |
| #0312 | Extensions | [Патч](ready/0312-extensions-json-render-reuse-type-alias-buffer.patch): JSON Render повторно использует буфер для алиасов названий виджетов. 10/10 и шесть побайтно одинаковых выводов. |
| #0313 | Core | [Патч](ready/0313-core-defer-discardable-active-catalog-fallback.patch): Настройки не строят запасной список моделей, если используют готовый каталог. 3/3 штатных, 6/6 изолированно. |
| #0314 | Desktop | [Патч](ready/0314-desktop-child-status-resolve-once-per-parent-text-run.patch): Статус дочернего окна пересчитывается один раз на пачку фрагментов родителя. Все события расширениям сохранены. 21/21 с #0273 и #0302, без GUI или IPC. |

[Проверка Core #0313](reports/wave68-core-lazy-catalog-native-stock.md): офлайн-сборка точного набора из 30 патчей, штатные холодный, прогретый и активный сценарии.
| #0315 | Desktop | [Патч](ready/0315-desktop-keep-last-agent-visual-binding-intent.patch): Поздняя проверка файла не отменяет более новый выбор оформления агента. 4/4 после #0254. |
| #0316 | Desktop | [Патч](ready/0316-desktop-sidebar-skip-ancestry-data-for-flat-catalog.patch): Каталог без дочерних чатов не строит данные дерева. 43/43; в примере с 50 000 сессий на 3,02 МиБ меньше запрошено у аллокатора. |
| #0317 | Extensions | [Патч](ready/0317-extensions-json-render-omit-unwritten-empty-children.patch): JSON Render не добавляет отсутствующий пустой children там, где Desktop уже подставляет пустой список. 10/10; с #0312 — 11/11. |
| #0318 | Modules | [Патч](ready/0318-modules-list-dir-count-render-bytes-once.patch): Размер ответа list_dir считается при сборе строк. 812 одинаковых выводов, 2/2. |

[Ещё два штатных теста #0313](reports/wave69-core-published-catalogue-projection.md): смена провайдера и одинаковые ID в разных маршрутах. **[Кандидат Core](candidates/core-keep-native-path-in-config-builder-target-metadata.patch), не применять в серии:** вычислять показываемый путь конфигурации из исходного Path, а не его отображаемой строки. 2/2 изолированно, штатная проверка ещё нужна.
[Сверка Extensions](reports/wave70-extensions-strict-checkpoint.md): 31/31 патч строго наложился и откатился на точных исходниках; каталог 13 пакетов актуален, 4/4 штатных Python-теста. #0303 требует #0292; #0312 и #0317 совместимы в обоих порядках.

[Путь Config Builder](reports/wave70-core-config-builder-native-path-layering.md): кандидат совместим с #0286 и #0313, штатная сборка ещё нужна.

**Кандидаты Desktop, не применять в серии:** [название режима](candidates/desktop-keep-named-mode-title-readable.patch) показывает ID вместо пустого заголовка; [поиск по списку сессий](candidates/desktop-sidebar-search-reuse-ascii-title-buffer.patch) использует один буфер для ASCII, Unicode-ветка прежняя. Наложение проверено; Rust-сборка не запускалась.
### #0319 и отдельные кандидаты

- **#0319 Desktop**, точная база `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [копирование tracked-конфигов](ready/0319-desktop-copy-tracked-native-filename-bytes.patch) больше не требует UTF-8 от имени на диске. На Linux новый тест с байтом FF падал до исправления; после 3/3 тестов реальных скриптов с подставным бинарником проверили имя, содержимое, режим и штатный отбор. Полный Portable, TAR и чтение этого имени в приложении не проверялись.
- [Desktop: описание пакета для строки настроек](candidates/desktop-keep-extension-nav-row-manifest.patch), та же база **после #0265 → #0280**. Один уже выбранный манифест вместо повторных поисков названия, подсказки и иконки. Строгое применение/откат и 240/240 синтетических сравнений. Rust/GUI не запускались.
- [Desktop: копирование выделения при прокрутке](candidates/desktop-append-virtual-selection-direct.patch), та же база. Скрытые строки идут прямо в итоговый текст. 287 934 сравнения модели совпали по байтам и порядку вызовов. Строгое применение/откат на чистой базе и после 94 патчей; с #0251 в обоих порядках. GPUI-тест добавлен, но не запускался.
- [Modules: индекс каталога JS OpenCode](candidates/modules-opencode-index-seed-without-array-pairs.patch), `34051698018278e1601defaf248d81fecbdf92c1`. 3/3 Node-теста извлечённого проектора, 192 варианта с побайтным совпадением JSON. С #0166 совместим в обоих порядках. Не относится к Rust-профилю OpenCode Go, запуск полного SDK не проверялся.

В Core два повтора оставлены: обход до 128 записей не читает журнал заново; резервное чтение страницы сохраняет одно обращение при неполном кэше. В текущей поставке все 13 расширений используют Rust; отложенную «Архитектуру» не меняли.
### #0320 и отдельные кандидаты

- **#0320 Desktop** на `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [один разбор короткого выбора пакета](ready/0320-desktop-share-headless-short-package-parsing.patch). Для известных пакетов без GUI формы вроде `-vp proteus-tabs` больше не включают лишнюю подготовку Zig. При широком или неясном выборе остаётся полный путь. Аргументы Cargo и обязательные проверки сохранены. Регрессия красная на старом скрипте, после 28/28 штатных Python-тестов с подставными Cargo и Zig. Настоящую Rust-сборку не запускали.
- [Core doctor](candidates/core-doctor-count-tools-without-specs.patch), `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: число инструментов берётся из реестра без сборки и сортировки полных схем. Строго на чистой базе и +30, 28 синтетических сценариев.
- [Выбор проекта](candidates/desktop-remove-absent-project-filter.patch), Desktop `f4c129e9`: убран фильтр по активному проекту, который единственный вызов всегда оставлял пустым. Строгое применение и откат, 269 синтетических сравнений, #0154 совместим в обоих порядках.
- [Композер](candidates/desktop-composer-copy-only-colors.patch), Desktop `f4c129e9`: сохраняет только цвета, не копирует тему целиком. Строгое наложение и откат на чистой базе и после 95 патчей; #0232 совместим в обоих порядках.
- [Markdown](candidates/markdown-borrow-unchanged-renderer-languages.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477` после #0278: при попадании в кэш цельного документа не создаётся список языков. С #0299 совместим в обоих порядках, 1 095 120 совпадений в Python-модели.
- [Каталог сессий](candidates/modules-catalog-load-facts-before-fresh-descriptor.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: хранение возвращает факты отдельно, список передаёт уже имеющийся дескриптор без лишней копии. Формат, границы проверок и fallback сохранены по исходникам; 3 проверки исходников и 600 синтетических сценариев JSONL/SQLite.

Пять кандидатов выше не собирались на Rust и не входят в набор интеграции.
### #0321 и отдельные кандидаты

- **#0321 Desktop**, точный `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [проверка SDK берёт два бинарника из ответа Cargo](ready/0321-desktop-use-emitted-sdk-conformance-binaries.patch), не угадывает путь `target/debug`. Без требуемого результата или при неверном манифесте сценарий прекращается вместо запуска старого файла. Остались два вызова Cargo, исходный lock, флаг conformance и обязательный smoke. Штатные Python-тесты проверили конфигурации с target triple и неверным артефактом: 48/48 целевых; дополнительная сверка 71/71 на точном наборе скриптов. Реальный Cargo, smoke с воркерами и весь релиз не запускались. С #0147 наложение и откат проверены.
- **#0320**: в заголовке diff исправлен только режим `scripts/test.py` на `100755`. Код, тестовые изменения и порядковый номер прежние. Строгое наложение и откат без предупреждений; 28/28 тестов сценария.
- [Core: меню режимов после освобождения блокировки](candidates/core-format-behavior-choice-from-captured-modes.patch), `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`. Форматтер получает снимок определений и выбранный ID вместо живого профиля. Порядок чтения и сохранение прежние. Тест добавлен, не запускался.
- [Desktop: повторный выбор уже выбранного режима](candidates/desktop-skip-noop-default-mode-invalidation.patch), `f4c129e9`. Не перерисовывает все настройки и не сбрасывает сообщение о сохранении. 398/436 → 436/436 синтетических сравнений; с #0297 оба порядка. Реальная смена режима проверяется как прежде.
- [Desktop: визуальный ключ панели активности](candidates/desktop-activity-key-single-format.patch), `f4c129e9`. Один проход форматирования. 12 120 сравнений с побайтным совпадением, строгое наложение на чистую базу и после 96 патчей. Ключи свежести и подтверждения не меняются.
- [SDK: готовые варианты настроек Context и Quota](candidates/sdk-metric-badge-move-owned-choices.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`. Идут в существующий `select_owned`; публичный API прежний, 120 сравнений JSON.
- [Standalone Context Pack](candidates/modules-context-standalone-register-selected.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`. Регистрирует запрошенный builder вместо трёх. Агрегатный режим, манифест и конфигурация прежние. Три проверки и оба порядка с #0188.

Запуск Rust не проводился. Пять кандидатов не входят в серию интеграции.
### Совместная проверка #0319–#0321 и пять кандидатов

[Отчёт и команда повтора](reports/wave75-verify-three-desktop-packaging-patches.md): **79/79** Python-тестов после трёх патчей на Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` против 75/75 на исходнике. Наложение и откат без предупреждений; байты и режимы файлов совпали с исходными, включая `100755` у `scripts/test.py`. Cargo, CI и Portable не запускались. Новых проверенных патчей для интеграции нет.

- [Core /addons](candidates/core-capture-addon-projection-before-provider-read.patch), `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: сохраняет нужные UI-метаданные и ссылки на провайдеров, не удерживает весь старый runtime при ожидании каталога. Строго на базе и стеке +30; нужен нативный прогон с обновлением профиля во время чтения.
- [Desktop: оформление окна](candidates/desktop-apply-window-style-without-device-preferences.patch), `f4c129e9`: применяет собственный снимок без общего объекта настроек и копии данных расширений. 128/128 сравнений порядка эффектов на модели; формат и сохранение прежние.
- [Desktop: видимость сохранённого дочернего чата](candidates/desktop-saved-child-visibility-without-pane-list.patch), `f4c129e9`: три обработчика не собирают список всех панелей ради одной проверки. 24 576 сравнений модели; на базе и после 97 патчей; с #0298 оба порядка.
- [Extensions: dev-упаковка рендереров](candidates/extensions-package-dev-renderer-feature-partition.patch), `9b9334bd89178befdd56abb57e3757fe5f511477`: делит сборку как в релизе, чтобы JSON и Mermaid не объединяли функции SDK с другими пакетами. Четыре целевых Python-теста с подставным Cargo, проверены все 13 манифестов, отказ без нужного артефакта и точное размещение файлов. Теперь две команды Cargo вместо одной; фактические фичи линковки и время dev-сборки не проверялись. Два интеграционных сценария требуют отсутствующий Cargo.
- [Modules: отдельный rg-search](candidates/modules-rg-search-register-only-declared-slot.patch), `34051698018278e1601defaf248d81fecbdf92c1`: standalone регистрирует только запрошенный слот, агрегат как прежде оба; конфигурация и поиск прежние. Три проверки исходников, совместимость с #0217.

Кандидаты не входят в интеграционную серию. Rust-сборок и нативных тестов не было.
### #0322 и отдельные проверки

- **#0322 Desktop** на `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [проверка релиза](ready/0322-desktop-run-portable-serialization-in-release-gate.patch) включает 10 автономных тестов блокировки, обновления и отката Portable, ранее пропущенных шаблоном поиска тестов. Только секции Desktop/all; без изменений приложения или сборки. Пять прогонов по 10/10, медиана подпроцесса 0,230 с на стенде. Строгое наложение и обратная проверка, в том числе после #0211 и #0321. [Подробности](reports/wave76-desktop-portable-transaction-test-discovery.md). Удалённый CI не запускался.
- [Диагностика Core /addons](diagnostics/core-test-addon-catalog-lifetime-during-profile-reload.patch), `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: тест без изменения продукта проверяет смену профиля во время ожидающего запроса каталога. Сам Python-воркер 3/3; целевой Rust-тест не запускался. Строгое применение отдельно и поверх кандидата освобождения поколения.
- [Desktop: отклонённый импорт ZIP](candidates/desktop-keep-rejected-zip-import-from-editing-draft-revision.patch), `f4c129e9`: отказ не сдвигает ревизию черновика. Проверки допуска и сообщения прежние. 66/144 → 144/144 на модели.
- [Desktop: состояние вкладок](candidates/desktop-tab-project-chat-status-only-for-chat.patch), `f4c129e9` **после #0261**: вкладки, не являющиеся живым чатом, не читают реестр живых чатов ради статуса. Строгое применение, включая стек из 97 патчей.
- [Modules: отдельный Skill Pack](candidates/modules-skill-pack-register-only-declared-slot.patch), `34051698018278e1601defaf248d81fecbdf92c1`: только запрошенный слот в отдельном процессе, оба как прежде в агрегате. Три проверки исходников и модели. С #0136 оба порядка. Из 20 отдельных пакетов 7 изначально регистрировали лишние слоты; общий роутер не добавлен из-за разных правил владения.
- Extensions: все 13 карточек каталога сопоставлены с тестовыми ZIP и манифестами. Проверки оставлены раздельно: карточку можно показать, даже если упаковщик отклоняет некорректную команду. Cargo и расширения не запускались.

Три Rust-кандидата и диагностический тест не входят в набор интеграции до нативной проверки.
### #0323 и отдельные кандидаты

- **#0323 Desktop** на `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [изолированное окружение тестовых Git-репозиториев](ready/0323-desktop-isolate-release-test-git-environment.patch). Настройки подписи коммитов и SHA-256 из вызывающего окружения больше не ломают тесты с локальными репозиториями. Два сбоя воспроизведены; после 25/25 штатных тестов, после #0147 и #0321 26/26. Окружение после класса возвращается; код выпуска и пользовательские настройки не меняются. Cargo и CI не запускались.
- [Desktop: сравнение конфигурации черновика без копии](candidates/desktop-compare-borrowed-module-config-before-copying-request.patch), `f4c129e9`. Копия создаётся лишь для изменённого слота. 2401/2401 одинаковых запросов в модели; на синтетическом неизменном слоте 256 копий пар → 0. Это не замер ОЗУ.
- [Desktop: заголовок панели из готового названия](candidates/desktop-render-extension-header-from-title.patch), `f4c129e9`. Панели расширений не требуют весь Workspace; поиск и кнопки остаются у списка сессий. Строгое наложение и откат на чистой базе и после 98 патчей.

Новых подходящих артефактов Actions для точных отслеживаемых ревизий не найдено. Rust и GUI для двух кандидатов не запускались. Core, Modules и Extensions оставлены без изменений: сравнение границ показало различия публичного порядка, момента валидации метаданных и смысла подписей.
### #0324, отдельный кандидат и документация

- **#0324 Desktop**, `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` **после #0322**: [Portable проверяется до сборки](ready/0324-desktop-run-portable-serialization-before-release-builds.patch). Десять быстрых проверок идут после первой сверки пинов. Их отказ не запускает Cargo или SDK; только секции desktop/all, прежняя финальная сверка сохранена. На старом порядке четыре регрессионных подслучая падали, после 88/88 выбранных штатных Python-тестов. Строгое наложение с #0321–#0323. [Отчёт](reports/wave78-desktop-early-portable-serialization.md). Реальный Cargo и CI не запускались.
- [Desktop: общий снимок списка сессий в отделённом окне](candidates/desktop-detached-share-session-catalog-snapshot.patch), `f4c129e9`: отделение не копирует весь список, изменение одного окна по-прежнему оставляет остальные независимыми. В модели для 50 000 сессий и трёх окон 150 000 → 0 копий записей **при открытии**, не замер ОЗУ. Сверены места записи в 361 исходнике, строго на базе и после 99 патчей. Rust и нативный перенос окна не проверены.
- [План нативной проверки отказа ZIP](reports/wave78-desktop-refused-zip-refresh-native-plan.md): отказ не должен отменять ожидающее актуальное чтение профиля; успешный импорт и реальная правка с отменой должны отклонять старый ответ. План без запуска GPUI или ZIP; не доказывает откат файлов.
- [Справочник compaction](docs/modules-doc-capability-default-contract.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: различены пустой дескриптор возможностей и значения по умолчанию встроенных адаптеров. Явный вложенный параметр по-прежнему важнее плоского. Только документация, 3 проверки источников и 11 синтетических комбинаций.
- Core и Extensions без правок: статус запуска и подсказка восстановления используют одну границу запуска, которую без изменения поведения не разводили. Тестовая упаковка одиночного Context запрашивает лишь свою цель и не принимает чужой одноимённый артефакт.

Кандидат Desktop и документация не входят в счётчик готовых патчей.
### Совместная проверка #0319–#0324

- [Точный прогон Desktop](reports/wave79-desktop-release-patch-checkpoint.md): шесть патчей вместе, **117/117** штатных Python-тестов. Применение и откат вернули исходные байты и режимы; #0320 оставил скрипт исполняемым. Python 1,737 с, стенд после тестов 461 496 логических и 708 608 выделенных байт, не пик и не размер сборки. #0147/#0211 сверены отдельно в Git. Cargo/CI не запускались, новых готовых патчей нет.
- [Риск общего каталога при отделении окна](reports/wave79-detached-catalog-risk.md): кандидат может перенести копию с открытия на первый кадр обновления, в том числе при эквивалентных данных. Граница проверки — отделение, первый refresh, закрытие с замером худшего кадра и пика памяти. Строгое применение и откат после 100 патчей прошли, нативного A/B пока нет.
- [Desktop: единая проверка черновика для статуса и кнопки](candidates/desktop-share-savebar-dirty-validation-query.patch), `f4c129e9`. 576/576 одинаковых состояний модели, с #0179 оба порядка. При нажатии «Сохранить» проверка повторяется как прежде; Rust/GUI не запускались.
- Core: `/sessions` не запускает чат при чтении, но HTTP-сокет появляется только после создания начального AppServer. Независимый старт чтения потребует изменения жизненного цикла и отдельной миграции, не точечного патча.
- Modules: `CommitStatus` уже сохраняет только запрошенную запись. Остановка до проверки хвоста изменила 84 из 204 синтетических исходов, поэтому не добавлена. Extensions: форма SVG приняла 162 примера и отклонила четыре неверных; два рендерера не требуют состояния друг друга.
### #0325 и границы запуска

- **#0325 Desktop**, `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [проверка исходников не ищет сходство переименованных файлов](ready/0325-desktop-skip-unused-rename-detection-in-release-source-status.patch). Ей нужны SHA и факт изменений, а не тип записи. В 14 реальных состояниях Git решение о чистоте не изменилось; 20/20 штатных тестов, наложение и откат после #0319–#0324. На грязном синтетическом дереве с 420 перемещениями проверка отказывала за 218 → 3,7 мс. Это не выигрыш чистой сборки. [Отчёт](reports/wave80-release-source-status-rename-cost.md).
- [Core: граница готовности HTTP](reports/wave80-core-sessions-readiness.md): чтение каталога в обычном Desktop происходит уже после запуска чата. Ранний `/sessions` без отдельного изменения жизненного цикла не ускорит обычный запуск. Есть более узкий эксперимент: передать уже существующую команду `--new-session` только новому локальному Core для явного Fresh; внешний backend и Restore не затрагивать. Это предложение по исходникам, без патча или замера.
- Modules/Core: холодный запрос схемы настроек может открывать полноценный воркер, включая инициализацию БД объявленного, но ещё не выбранного SQLite-модуля. Второй путь при `tools.owners` получает определения инструментов через обычный воркер. Для отдельного получения метаданных нужно закрыть оба пути и сохранить показ форм невыбранных модулей. 6 проверок по 16 исходникам; БД, Core и модули не запускались.
- [Desktop: скрытые редакторы хранилища](candidates/desktop-skip-hidden-storage-parameter-ui.patch), `f4c129e9`: страница только для чтения не создаёт невидимые редакторы и не выдаёт в поиске отсутствующие на ней поля. 64/64 синтетически, строгое применение и откат. Rust/GUI не запускались.
- [Контракт нативного теста отделённого окна](reports/wave80-detached-native-contract.md) и [валидатор трассы](reports/analyze-detach-trace.py): отделение → эквивалентное обновление каталога → закрытие, худший фактический кадр и PSS. Одна синтетическая трасса прошла, 12 неверных отклонены. Это анализатор, не нативный прогон.
- Extensions: пустая сессия в Context не читает чужой кэш. Сброс кэша при событии соседней сессии пока сохранён: SDK даёт обработчику имя, но не адрес сессии события.

### Перед интеграцией

- Базы в таблице относятся к отдельным патчам. Это не подтверждение того, что все серии применяются вместе на одном наборе ревизий. Кандидаты и архивные находки не включайте автоматически.
- **Core:** для #0081 сначала примените #0003. На `d02b36f` контекст цепочки #0003 → #0037 → #0052 → #0081 совпал; #0081 на чистой базе не применяется.
- **Extensions:** на `3b114118` применяйте #0094 **вместо** #0001 и #0005. Он сохраняет рабочие модели при частичном сбое и остальные настройки при пустом каталоге; ошибку не скрывает. #0039 совместим. Историческая пара оставлена для базы `8f6e823`.
- [Отчёт проверки наложения](reports/wave15-pinned-apply-audit.md): до #0091–#0094 проверены все 86 файлов в `ready/`; 83 применились вместе на четырёх закреплённых ревизиях. На копии получившихся деревьев отдельно проверено, что #0091–#0094 применяются поверх этих 83. При таком порядке всего применяется 87 патчей из 90, три исторических (#0001, #0004, #0005) исключены. Сборка всей серии не запускалась.
- **Modules:** не накладывайте #0004 без переноса на `6b19a3db`. В этом исходнике уже есть пересекающееся [улучшение диагностики Bubblewrap](https://github.com/Proteus-harness/Proteus-modules/commit/a43dd02862df8a1ad3e108645eede9743d5de839); отказ при неработающей изоляции сохранён. Причина сбоя на машине пользователя не установлена.

Порядок и пересечения выше сверены по исходникам; полной сборки серии не было. В соответствующей чистой рабочей копии: `git apply --check <patch>`, затем `git apply <patch>`. Для проверки: `cargo test --locked -p extension-model` или `cargo test --locked -p model-pack --lib adapters::openai::go::tests::existing_worker_can_encode_a_discovered_model_before_describe -- --exact`. Папки candidates и diagnostics не входят в набор для интеграции.

Ещё один подтверждённый по исходникам стык Desktop `b90e4993591c63930283762c6cd288549ffa02d7`: рантайм виджетов принимает неиспользуемый Window; кроме того, вложенная страница любого попапа определяется по Picker с действием «назад». Первый случай простой, второй требует теста совместимости существующего выбора модели; патчей на него здесь нет.

## Документация

- [Ошибки инструментов и JSON-RPC](docs/0008-sdk-error-contract-doc.patch), Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf`. Штатный отрицательный результат, сбой вызова и специализированные данные ошибки не подменяют друг друга.
- [Возможности модельного модуля](docs/0009-model-runtime-capabilities-doc.patch), Modules `10c2fdfe797ce7777750bb85e88b5e5bb82e0b2e`. Справка описывает все четыре возможности и условия их согласования.

Оба патча только для документации, применимость проверена вперёд и назад на точных базах. Код, протокол и права не меняются.

- [Этапы сбоя подключения модуля](docs/0010-module-failure-stages-doc.patch), Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf`. Разделяет статический план, старт процесса, начальный обмен и вызов операции.
- [Профили и воркеры в чистом Portable](docs/0011-portable-profile-worker-coverage-doc.patch), Desktop `b90e4993591c63930283762c6cd288549ffa02d7`. Из исходников видно, что конфиги `pi`, `opencode` и `codex-go*` копируются, но соответствующие дополнительные воркеры не входят в полную поставку. Готовый архив не проверялся.
