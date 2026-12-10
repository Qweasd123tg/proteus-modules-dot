# Proteus: снижение связности

Независимый аудит Core, Modules, Desktop и Extensions, не часть переезда P5–P9. В [снимке первого рубежа](https://github.com/Qweasd123tg/proteus-modules-dot/tree/99bf6b3d1a3f212d5d6976e7eb3e0a946fe22cce/coupling/ready) было 500 проверенных патчей. Текущий ориентир — 2 000; в счёт идут только проверенные файлы в `ready/`. [Памятка по выбору и применению](APPLY.md) отличает обязательные зависимости от проверенных сочетаний и альтернатив. Все патчи вместе как единый стек не проверялись; исходные репозитории этот пакет не меняет.

| Файл | Исходный репозиторий / точная база | Проверка |
|---|---|---|
| [Выбор модели при сбое каталога](ready/0001-model-catalog-degradation.patch) | Extensions `8f6e8231ade897cf3201626769321810fabd3e3d` | Оба новых теста падали до патча, после 23/23 на сокращённом нативном стенде без SDK HTTP, с локальными версиями зависимостей. Не полный `--locked` и не Desktop. |
| [Каталог OpenCode Go при подготовке запроса](ready/0002-go-catalog-request-order.patch) | Modules `10c2fdfe797ce7777750bb85e88b5e5bb82e0b2e`; Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf` | До патча 0/1, после 1/1 на точных исходниках с исходным Cargo.lock, без запроса к провайдеру. |
| [Один снимок настроек модели](ready/0003-core-settings-snapshot.patch) | Core `8b2ad89bfd2881168b308859c10cdf2757deb3cf`; рабочие модули `10c2fdfe797ce7777750bb85e88b5e5bb82e0b2e` | До патча сценарий терял настройку при одновременной смене провайдера; после прошли 17/17 нативных тестов AppServer session_model с настоящим JSONL-воркером и тестовой моделью, без GUI и Portable. |
| [Обновление списка Files независимо от Git](ready/0474-extensions-files-refresh-while-git-pending.patch) | Extensions `9b9334bd89178befdd56abb57e3757fe5f511477` | Кандидат проверен нативно и заменён #0474; старую версию вместе с ним не применять. |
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
- Core: кандидат для `doctor` прошёл нативную проверку. Применяйте [готовый #0499](ready/0499-core-doctor-count-tools-without-specs.patch), а не оба варианта.
- [Выбор проекта](candidates/desktop-remove-absent-project-filter.patch), Desktop `f4c129e9`: убран фильтр по активному проекту, который единственный вызов всегда оставлял пустым. Строгое применение и откат, 269 синтетических сравнений, #0154 совместим в обоих порядках.
- [Композер](candidates/desktop-composer-copy-only-colors.patch), Desktop `f4c129e9`: сохраняет только цвета, не копирует тему целиком. Строгое наложение и откат на чистой базе и после 95 патчей; #0232 совместим в обоих порядках.
- Исторический кандидат Markdown заменён [проверенным #0452](ready/0452-extensions-markdown-borrow-unchanged-renderer-languages.patch) с поправкой тестовых вызовов. Не применять прежний файл вместе с ним.
- Исторический кандидат каталога сессий прошёл нативную проверку и переведён в [#0394](ready/0394-modules-catalog-load-facts-before-fresh-descriptor.patch). Это один патч, не применять оба файла.

Пять кандидатов выше не собирались на Rust и не входят в набор интеграции.
### #0321 и отдельные кандидаты

- **#0321 Desktop**, точный `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [проверка SDK берёт два бинарника из ответа Cargo](ready/0321-desktop-use-emitted-sdk-conformance-binaries.patch), не угадывает путь `target/debug`. Без требуемого результата или при неверном манифесте сценарий прекращается вместо запуска старого файла. Остались два вызова Cargo, исходный lock, флаг conformance и обязательный smoke. Штатные Python-тесты проверили конфигурации с target triple и неверным артефактом: 48/48 целевых; дополнительная сверка 71/71 на точном наборе скриптов. Реальный Cargo, smoke с воркерами и весь релиз не запускались. С #0147 наложение и откат проверены.
- **#0320**: в заголовке diff исправлен только режим `scripts/test.py` на `100755`. Код, тестовые изменения и порядковый номер прежние. Строгое наложение и откат без предупреждений; 28/28 тестов сценария.
- Core: кандидат про освобождение блокировки меню режимов прошёл нативную проверку. Применяйте [готовый #0496](ready/0496-core-render-behavior-menu-after-config-unlock.patch), а не оба варианта.
- [Desktop: повторный выбор уже выбранного режима](candidates/desktop-skip-noop-default-mode-invalidation.patch), `f4c129e9`. Не перерисовывает все настройки и не сбрасывает сообщение о сохранении. 398/436 → 436/436 синтетических сравнений; с #0297 оба порядка. Реальная смена режима проверяется как прежде.
- Desktop: кандидат визуального ключа панели активности прошёл нативную проверку. Применяйте [готовый #0497](ready/0497-desktop-activity-key-single-format.patch), а не оба варианта.
- Кандидат SDK для готовых вариантов выбора проверен и перенесён в [#0462](ready/0462-extensions-sdk-metric-badge-move-owned-choices.patch). Старый файл вместе с ним не применять.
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
### #0326 и кандидаты

- **#0326 Desktop**, точная база `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [проверка готовых расширений](ready/0326-desktop-reject-non-u32-protocol-in-ready-extension-check.patch) больше не считает JSON `4.0` или `4e0` версией `4` при сравнении с Native. Строки, bool, null и числа вне u32 отклоняются; обычный целый номер проходит прежнюю проверку. Старый скрипт принимал дробные формы; после 32/32 штатных Python-тестов с подставным Cargo. Путь readiness без Native оставлен как прежде.
- [Desktop: передача Fresh локальному Core](candidates/desktop-owned-fresh-core-starts-empty.patch) передаёт глобальный `--new-session` только при новом локальном Fresh, не меняет Restore/Attach/Codex, `http_ready` и последующий Desktop POST. На точном исходнике и после 101 патча строгое применение и откат. Тест 12 вариантов аргументов добавлен, не запускался. **Кандидат не для интеграции:** поддержка флага в Core из `PROTEUS_BIN`/PATH не подтверждена. [Условия допуска и обе ревизии Core](reports/wave81-core-fresh-cli-acceptance.md).
- [Desktop: неизвестный каталог MCP не равен пустому](candidates/desktop-distinguish-missing-mcp-catalog-from-empty-list.patch), `f4c129e9`: текст отличает отсутствие своих серверов от недоступного списка из пакетов. 33/36 → 36/36 синтетически, с #0225 оба порядка. Rust/GUI не запускались.
- [Метаданные SQLite Memory без экземпляра хранилища](reports/wave81-sqlite-metadata-discovery-design.md): статические описания можно построить до выбора модуля, но нужны оба пути Config Builder и тест отсутствия открытия/файлов БД. Это план, не ABI или патч.
- [Адрес события Context](reports/wave81-context-event-address.md): Desktop отправляет адрес, SDK колбэку его не даёт; текущий host.session не заменяет адрес события. Без догадки по активному окну, глобальный сброс не менялся.
### #0327 и границы совместимости

- **#0327 Desktop** на `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` после #0326: [предварительная проверка отклоняет дубли в required_features](ready/0327-desktop-reject-duplicate-required-extension-features.patch) как сам Desktop. Две регрессии: локальный запуск не доходит до Cargo-заглушки, Portable не публикует подготовленную папку. Единичный поддерживаемый feature проходит, прежняя диагностика неизвестных и неверно типизированных значений сохранена. 67/67 → 69/69 штатных Python-тестов. Реальный Cargo/SDK/CI не запускались.
- [Desktop: клик по результату поиска настроек](candidates/desktop-keep-pointer-on-current-settings-search-destination.patch), `f4c129e9`: прежде чем переходить, убеждается, что цель ещё в актуальных результатах. Смена порядка не меняет цель. 225/860 → 860/860 на модели; совместим с кандидатом навигации расширений в обоих порядках. Rust/GUI не запускались.
- [Modules: чистое построение описаний SQLite Memory](candidates/modules-build-memory-tool-specs-without-store-after-0282.patch), `34051698018278e1601defaf248d81fecbdf92c1` **после #0282**: описания remember/recall теперь не требуют Store. Формирование DTO совпало на синтетическом сравнении, с #0201 проверены оба порядка; Rust-тест добавлен, не запускался. Это основа, а не устранение старта воркера.
- [Fresh и сторонний Core](reports/wave82-fresh-provenance.md): Portable и пользовательский запуск могут передать одинаковый PROTEUS_BIN; соседний путь, PATH и манифест источников не доказывают наличие флага в запускаемом бинарнике. Кандидат Fresh не переносится в готовую серию; повторный запуск без флага не добавлялся.
- [Манифест и tool.list](reports/wave82-tool-list-manifest-boundary.md): одна и та же инициализация фикстуры объявляет разные инструменты в зависимости от среды. Кэш манифеста не заменяет список. Холодные запросы схемы и списка инструментов нужно проверять независимо.
- [Адрес события Context](reports/wave82-event-address-compatibility.md): возможный совместимый путь только на время callback, без подмены смонтированной сессии. 216 сравнений совместимости и 216 проверок сброса на модели. Пока протокол, SDK и поведение не менялись.
### Совместная проверка #0326/#0327 и отдельные кандидаты

- [Общая фикстура манифеста](reports/wave83-desktop-shared-catalog-manifest-conformance.md): обе правки прошли 69/69 штатных Python-тестов, строгое наложение и откат. Готовый Rust-пример разделяет исходную папку `demo` и установленную `catalog-demo`. Обе Python-проверки ещё пропускают неверное **установленное** имя папки; в проверке готового пакета также ещё проходит `4.0`. Это подтверждённые расхождения, не исправления.
- [Core: пассивное чтение профиля не держит чат](candidates/core-profile-watch-observe-without-retaining-session.patch), `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: уже допущенное чтение всё ещё может завершиться после закрытия, но следующая проверка и публикация требуют живого владельца. 12 синтетических сравнений, строгое наложение и откат. [Границы и будущий Rust-тест](reports/wave83-profile-watch-lifetime.md).
- [Desktop: недоступный источник каталога](candidates/desktop-distinguish-unknown-catalog-source-from-empty.patch), `f4c129e9`: не показывает «пусто», пока нужный источник не загрузился. 6/9 → 9/9 на модели, строгое наложение и откат.
- Кандидат Launcher проверен на точной модели истории папок и опубликован как [#0477](ready/0477-desktop-launcher-skip-unchanged-preferences.patch). Старый файл вместе с ним не применять; реальное окно не проверялось.
- Кандидат Extensions Git для неполного списка веток проверен и перенесён в [#0456](ready/0456-extensions-git-branch-inventory-truncated-display.patch); старый файл вместе с ним не применять.
- [Modules DCP: не нормализовать первые настройки дважды](candidates/modules-dcp-normalize-first-binding-once.patch), `34051698018278e1601defaf248d81fecbdf92c1`: сохраняет проверку равенства настроек hook/tool и ответы. 3/3 Node-проверки с заглушкой, 364 сравнения ответов. Экспериментальный DCP полностью не запускался.

Новых готовых патчей нет. Rust/GUI/Cargo и CI не запускались.
### #0328–#0329 и отдельные кандидаты

- **#0328 Desktop**, `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` после #0326/#0327: [проверка идентификатора установленного расширения](ready/0328-desktop-check-final-installed-extension-id.patch). Сопоставляет id манифеста с конечной папкой; исходный каталог не обязан называться так же. Общая Rust-фикстура `demo` → `catalog-demo` выявила два ложнозелёных пути. При отказе прежний Portable не меняется, совместная замена Desktop + Extensions может его исправить. 115/115 Python-тестов с локальными фикстурами; Cargo/полный Portable не запускались. Дробная версия в релизной проверке остаётся отдельным вопросом.
- **#0329 Modules**, `34051698018278e1601defaf248d81fecbdf92c1`: [форма и проверка настроек OpenCode-компактора](ready/0329-modules-opencode-share-compaction-config-metadata.patch) используют один набор ключей и модуль без SDK-импортов. Форма, тексты ошибок и сжатие не изменились. Три штатных Node-теста и две сверки точных исходников, 464 сравнения паритета. Наложение и откат строгие; полный SDK/воркер не запускались. Это JS OpenCode, не нативный Go-провайдер.
- [Desktop: обвязки редактора при первом показе](candidates/desktop-build-composer-views-on-render.patch), `f4c129e9`: сохранённый дочерний чат не строит невидимые ввод и кнопку отправки. Сам черновик, фокус, перенос и запросы не меняются. Проверено 478 файлов, 524 288 переходов модели и обратное наложение на базу/очередь. Rust-тесты добавлены, не запускались.
- Кандидат Quota для пустых метаданных проверен и перенесён в [#0467](ready/0467-extensions-quota-hide-metadata-only-badge.patch); прежний файл вместе с ним не применять.
- [План четырёх прогонов Fresh](reports/wave84-fresh-ab-native-plan.md) проверяет пины, готовность и неизменность старого журнала; без исполнения и без вывода о сторонних Core.
- [Кто отвечает за пустой каталог](reports/wave84-catalog-status-source-ownership.md): нашёл частный случай, когда выбранный источник подтвердил пустой список, но ждёт другой. Не добавлял общий тип к разным каталогам; код не менялся.
### #0330 и отдельные проверки

- **#0330 Desktop** на `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` после #0326–#0328: [Portable использует ту же проверку целого номера протокола](ready/0330-desktop-share-u32-extension-protocol-validation-with-portable.patch), что запуск из исходников. `4.0` и `4e0` отвергаются, `4` проходит. При ошибке старая установка не меняется; совместная замена Desktop и Extensions всё ещё может её исправить. 117 штатных Python-тестов и 10 дополнительных сценариев, наложение и обратная проверка. [Отчёт](reports/wave85-desktop-packaged-extension-protocol-type.md). Cargo и CI не запускались.
- [Desktop: загрузка выбранного каталога](candidates/desktop-scope-catalog-loading-placeholder.patch), `f4c129e9`: другой обновляющийся источник больше не скрывает подтверждённый пустой список выбранного. «Все каталоги» по-прежнему учитывает все источники; кэшированные строки сохранены. 10/12 → 12/12 на модели, наложение совместимо с Wave83 в обоих порядках.
- [Core: тест освобождения наблюдаемого профиля](diagnostics/core-test-profile-observation-owner-and-debounce.patch), `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: два теста проверяют потерю владельца во время чтения и появление/снятие ошибки после повторного наблюдения. С кандидатом Wave83 применяются в обоих порядках. Это диагностический патч без Rust-прогона.
- [Риски отложенного редактора](reports/wave85-composer-render-rehost.md): по исходникам фокус/черновик остаются теми же при переносе. Нативный допуск: отделение до и после первой отрисовки, отказ открытия, последующий ввод. Для проверки дочернего чата стенд ещё нужно дополнить ответом на /history/page.
- Без изменений: Terminal предпросмотр не запускает терминал, одноимённый живой терминал изолирован окном. OpenCode prompt уже имеет единственного владельца схемы, 3 Node-проверки на 21 сценарии; строгий общий нормализатор изменил бы обработку пустых настроек.
### Совместные проверки после #0330

- [Desktop: совместимость манифестов](reports/wave86-desktop-packaging-path-parity.md): #0326–#0328 и #0330 вместе, 117/117 штатных Python-тестов. Строгое применение и откат. Dev использует PATH, Portable требует упакованные файлы; возможность исправления старой установки сохранена. #0329 относится к Modules.
- [Core: нативная проверка владения](reports/wave86-core-lifetime-native-gate.md): 2 кандидата и 2 диагностических патча накладываются и откатываются совместно. Watcher и /addons нужны разные фикстуры, но достаточно одного libtest-бинарника на A/B-дерево для трёх сценариев. Rust, Core и IPC не запускались.
- [Desktop: совместимость состояний каталогов](reports/wave86-catalog-status-composition.md): два кандидата и три готовых патча дали одно дерево в четырёх порядках, #0185 нужен перед #0207. Проверены загружающийся, неизвестный, пустой и сохранённый источники, ошибки README и предпросмотр на модели. GUI не запускался.
- [Фикстура chat-spaces для сохранённого дочернего чата](diagnostics/chat-spaces-opt-in-saved-child-tail.patch): опциональный `--saved-child-tail` добавляет первый хвост в синтетическом `GET /history/page`, не возобновляя сессию. По умолчанию без изменений. 11/11 → 13/13 Python-тестов; Rust и окно не запускались. Тестовый патч вне готовой серии.
- [Extensions: сочетание Git и Quota](reports/wave86-extensions-no-data-composition.json): оба кандидата дают одно дерево в обоих порядках поверх 31 патча; откат восстановил 61 проверенный файл. 6 статических сценариев и 72 сценария модели.
- [Modules: установленная копия #0329](reports/wave86-opencode-package-0329.json): штатные 3 Node-теста, тесты установщика 3/3 до и после. Новый файл появился в собранной установщиком с подставным npm папке и импортировался через Node. SDK, воркер и сеть не использовались.

Новых патчей для интеграции нет.
### #0331 и отдельные кандидаты

- **#0331 Desktop**, `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [проверка релиза раскрывает домашний путь](ready/0331-desktop-resolve-release-source-home-prefix.patch) в значении `PROTEUS_*_SOURCE`, как обычное разрешение источников. Путь с пробелом через `~/` падал, абсолютный работал, после 9/9 штатных офлайн-тестов с локальным Git. Пины, чистота и версия проверяются как прежде; применялось после #0147 и #0321–#0325. [Отчёт](reports/wave87-release-home-source-override.md). Cargo/CI не запускались.
- [Core: запрос квоты удерживает только нужный адаптер](candidates/core-read-quota-without-retaining-runtime-snapshot.patch), `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: не держит остальной реестр, пока ждёт провайдера. Ошибки и защита от ответа старого поколения сохранены. Строгий откат, шесть сценариев модели, [нативная проверка ещё нужна](reports/wave87-core-quota-owner.md).
- [Desktop: статус зависимости инструмента](candidates/desktop-distinguish-tool-dependency-draft-and-live-status.patch), `f4c129e9` **после #0290**: отличает несохранённую настройку от фактической регистрации. 39/48 → 48/48 синтетически, права и сохранение прежние.
- [Desktop: интерес расширения до поиска пути чата](candidates/desktop-session-interest-before-scope-lookup.patch), `f4c129e9`: не ищет путь для событий, которые подписка отбрасывает, читает текущий манифест. 16 384 модельных сценария доставки, порядок/фильтрация по сессии прежние по исходникам. Rust/IPC не запускались.
- [Modules Codex: подсчёт размера FileRef](candidates/modules-codex-count-file-ref-text-without-copy.patch), `34051698018278e1601defaf248d81fecbdf92c1`: не создаёт вторую строку из содержимого файла, реальный вывод и подсчёт используют один формат. 360 синтетических сравнений; Rust-тесты добавлены, не запускались. Это не измеренный выигрыш ОЗУ приложения.
- JSON Render без изменений: предпросмотр не зависит от сессии, отсутствующий исходник обычного блока даёт ошибку, не прежний виджет. Проверена Python-схема встроенного примера.
### #0332 и уточнение проверок

- **#0332 Desktop** на `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [не считать пустой путь к расширениям текущей папкой](ready/0332-desktop-reject-empty-ready-extension-directory.patch). Явное `.` работает как прежде, отсутствие переменной использует базовый комплект. Пустое значение раньше доходило до заглушки Cargo; теперь 35/35 офлайн-тестов. Строгое применение и откат на базе и после Desktop-части #0326–#0330. [Отчёт](reports/wave88-runner-explicit-empty-extensions.md). Cargo, приложение и CI не запускались.
- [Core: тест квоты на смене профиля](diagnostics/core-test-quota-owner-and-epoch-precedence.patch): подставной локальный провайдер проверяет освобождение ненужного поколения, приоритет ошибки провайдера и отклонение устаревшего успешного результата. Строго в обоих порядках с кандидатом Wave87; нативные тесты не запускались.
- [Desktop: проверка фильтра подписки](reports/wave88-session-interest-gate.md): пропускаемый поиск только читает адрес. Нативный сценарий проверит замену манифеста, события чужой сессии и дедупликацию между окнами. Продуктовый код не менялся.
- [Desktop: статус и поиск настроек](reports/wave88-tool-status-search-composition.md): оба порядка кандидатов дают одно дерево; 12/12 синтетически. «Доступен» относится к последнему принятому снимку, не к разрешению запуска.
- [Codex FileRef: область реального выигрыша](reports/wave88-codex-fileref-acceptance.md): обычный Codex уже передаёт оценку. Кандидат полезен запасному пути и локальному сжатию. Для 8 файлов по 1 МиБ модель убирает около 8 МиБ суммарно форматируемых строк, но раньше одновременно жила лишь одна. Пик и время не измерялись, приоритет низкий до замера.
- Extensions: режимы предпросмотра уже разнесены в #0247. Повторное открытие сбрасывает свой экземпляр, соседний сохраняется. Проверка точных исходников и модели; без нового патча.
### #0333 и кандидаты обычного пути

- **#0333 Desktop**, `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [короткий флаг релиза сохраняет conformance-проверку расширений](ready/0333-desktop-keep-extension-conformance-for-short-release-flag.patch). `scripts/test.py --extensions -r` ведёт себя как `--release`, не теряет отдельный тест и возвращает его сбой. Явные фильтры прежние. 29/29 Python-тестов, строгое применение на базе и после #0320. [Отчёт](reports/wave89-short-release-conformance.md). Cargo и CI не запускались.
- [Core: чтение проекта держит путь вместо всего чата](candidates/core-workspace-reads-keep-only-admitted-root.patch), `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: только допущенный GET, проверки адреса и ошибки прежние; запись без изменений. 11 маршрутов по исходникам и восемь синтетических сценариев, [нативный тест ещё нужен](reports/wave89-core-workspace-root-owner.md).
- [Desktop: отметка только для чтения относится к профилю](candidates/desktop-scope-profile-readonly-badge.patch), `f4c129e9`: не показывает личные настройки как заблокированные; права и сохранение прежние. 90/102 → 102/102 синтетически.
- [Desktop: упорядочивать только виджеты активности](candidates/desktop-project-activity-catalog-before-ordering.patch), `f4c129e9`: для отсортированного каталога берёт включённые виджеты; смешанный каталог идёт прежним путём. 261 240 сравнений модели; искусственный каталог из 128 расширений 24 768 → 520 сравнений, не замер скорости.
- [Modules OpenAI Responses: одна запись состояния потока](candidates/modules-openai-share-stream-text-position.patch), `34051698018278e1601defaf248d81fecbdf92c1`: фаза и индекс видимой части в одной записи. 4096 дельт: 8192 → 4096 логических обращений к индексу; 20 736 сравнений модели. Rust-тест не запускался, времени и ОЗУ не измеряли.
- Extensions: категории уже проецируются из одного JSON-индекса; состояние приложения нужно только отметкам установки. Без правок.

Четыре кандидата не входят в серию интеграции.
### #0334, понятная диагностика и проверка кандидатов

- **#0334 Desktop**, `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: [пустой override исходников релиза отвергается явно](ready/0334-desktop-reject-empty-release-source-override.patch), не превращается в cwd. Раньше пустое значение проходило только при подходящей чистой копии; проверка SHA не обходилась. Без переменной сохраняется закреплённый checkout, `~/…` из #0331 работает. 10/10 офлайн-тестов, [отчёт](reports/wave90-release-explicit-empty-source.md). Cargo и CI не запускались.
- [Кандидат Native Desktop: объяснить пустой путь расширений](candidates/desktop-diagnose-empty-extensions-override.patch): установленный Desktop и Portable обходят Python-проверку #0332. Для пустого OsString показывается причина отсутствия встроенных расширений; пользовательские видны, автоматическая подстановка не добавляется. Явный `.`, реальная пустая и отсутствующая папки по-прежнему различаются. 12/12 модели, строгое применение с #0284 в обоих порядках; Rust-тесты не запускались.
- [Проверка отметки профиля](reports/wave90-profile-readonly-native-regression-plan.md): ошибки предпросмотра и повторного чтения не подменяют право записи, 102/102 сравнений модели и строгая совместимость серии.
- [Проверка сортировки активности](reports/wave90-activity-catalog-discovery.md): быстрая ветка достижима, но на закреплённом наборе с порядком по умолчанию сравнения не уменьшаются (12 → 12); с пользовательским порядком модель дала 273 → 12. 20 042 проверки по составу/порядку; кандидат пока вне серии.
- [Core: чтение файла после закрытия чата](reports/wave90-workspace-admission-gate.md): прежний допущенный запрос должен завершиться в исходной папке, новый к закрытому чату штатно отклоняется. План нативной проверки, не выполненный тест.
- [OpenAI Responses: проверка объединённого состояния потока](reports/wave90-openai-stream-review.md): 3 смешанных сценария и 77 824 модельных перехода без расхождений. Поздняя фаза, пустой текст и итоговое восстановление остаются как прежде. Rust/сеть не запускались, патч остаётся кандидатом.
### Контрольная точка перед нативной сборкой

- [Совместная проверка скриптов](reports/wave91-release-runner-joint-receipt.md): #0331–#0334 и исправленный #0320 на точном Desktop, 10/10 целевых Python-тестов. 15/15 проверенных патчей наложились и откатились, вернув байты и режимы.
- [Матрица Core](reports/wave91-core-native-owner-source-matrix.json): 38 строгих последовательностей применения и отката на точной выборке и после +30; семь кандидатов/диагностик и 11 файлов. Первый нативный прогон — watcher и quota на подставных данных без провайдера, затем /addons с локальной Python-фикстурой. Для чтения файла после закрытия сессии пока план.
- [Modules: одна сборка для SSE и FileRef](reports/wave91-modules-shared-compile-plan.md): сначала обычный поток OpenAI Responses, затем запасной подсчёт FileRef. SQLite отдельно; запуск базы этим не доказывается. Нужны Rust/Cargo 1.95.0, точные зависимости и кэш.
- [Desktop: редактор при переносе окна](reports/wave91-desktop-native-test-priority.md): шесть порядков двух кандидатов и тестовой фикстуры дали одно дерево; Python 13/13. Нативно проверить черновик и фокус, затем сохранённый дочерний чат; панель активности мерить с пользовательским порядком отдельно от штатного.
- [Desktop: два нативных сценария настроек](reports/wave91-minimum-native-settings-checkpoint.md): 15 патчей на 26 исходниках наложились в проверенных порядках и откатились. Фикстуры разделяют «только чтение», устаревший клик и неизвестный/пустой/загружаемый источник.
- [Desktop: диагностика пустого пути расширений](reports/wave91-installed-empty-extension-override-checklist.md) не меняет приоритет пользовательских установок; совместима с #0332. Навигация и приложение нативно не запускались.

На доступном стенде нет закреплённого Rust и офлайн-кэша Cargo. Новых готовых патчей нет; по #0334 их 330.
[Точные команды для нативного прогона Core](reports/wave91-core-native-owner-acceptance.md): четыре in-process проверки watcher и quota первыми, затем один локальный сценарий /addons. Приостановленные кандидаты не включены в готовую серию.
### #0335: восстановление локального кэша Ghostty

[Патч](ready/0335-desktop-rebuild-malformed-ghostty-cache-receipt.patch) на Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: если локальная квитанция читается как JSON, но имеет неправильную форму, используется штатная перепроверка, а не падение с AttributeError. Два сбоя воспроизведены, после 13/13 штатных Python-тестов. Контрольные суммы и команды сборки не меняются; настоящий Ghostty/CI не запускались. [Отчёт](reports/wave92-ghostty-local-receipt-recovery.md).
### #0336–#0338: три проверки удержания Core теперь прошли нативно

На `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, чистое наложение и совместная нативная проверка поверх Core +30. [A/B и точные деревья](reports/wave92-native-core-owner-ab.md): 2/5 до (три ожидаемых падения на удержании) и 5/5 после.

- [#0336 watcher](ready/0336-core-profile-watch-observe-without-retaining-session.patch): закрытый чат не удерживается пассивным чтением профиля. Обработка повторной ошибки сохранена.
- [#0337 quota](ready/0337-core-read-quota-without-retaining-runtime-snapshot.patch): запрос к провайдеру не держит весь прежний runtime, ошибки и отклонение устаревшего результата прежние.
- [#0338 addons](ready/0338-core-capture-addon-projection-before-provider-read.patch): ожидание каталога держит только нужные данные и провайдеры. Локальный сценарий смены профиля прошёл.

Эти готовые файлы заменяют прежние одноимённые кандидаты и диагностические патчи для этих трёх изменений. Старые файлы не прибавлять.

### Wave 93: состояние потока, граф Git и подсчёт FileRef

- [#0339 OpenAI Responses](ready/0339-modules-openai-share-stream-text-position.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: фаза и последний непустой фрагмент хранятся вместе. [Нативное сравнение](reports/wave93-native-openai-stream.md) на исходном lock, без сети и модели. Применять вместо одноимённого кандидата.
- [#0340 Git Graph](ready/0340-extensions-git-graph-lane-occupancy.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: последняя занятая строка заменяет поиск по старым коммитам. [Точная раскладка](reports/wave93-extensions-git-graph-lanes.md) совпала в 3 075 сценариях; 5/5 штатных тестов изолированного модуля до и после.
- [#0341 FileRef](ready/0341-modules-codex-count-file-ref-text-without-copy.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: при подсчёте длины не создаётся копия вложения. [Нативный A/B](reports/wave93-modules-codex-fileref-count.md): 58/58 до и 60/60 после; на восьми вложениях по 1 МиБ 24 → 0 запросов памяти именно в операции подсчёта. Применять вместо одноимённого кандидата.
- [#0342 Config Builder](ready/0342-core-config-builder-native-target-path.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: путь к overlay вычисляется из исходного пути, а не из его отображаемой строки. [Нативный A/B](reports/wave93-core-native-profile-target.md): до патча терялся `config-builder.toml` у не-UTF‑8 каталога; после 4/4, в том числе HTTP. Применение проверено на чистом Core и после +33.
- [#0343 Символы расширений](ready/0343-desktop-extension-only-symbol-inventory.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: упаковщик больше не перебирает общую папку `bin` для выбранных Extensions. [49/49 штатных тестов](reports/wave93-extension-split-symbols.md) отдельно и после #0253. Побайтное сравнение ELF/символов выполнено на синтетическом стенде; полный Portable не собирался.


### Wave 94: описания инструментов и область проверок

- [#0344 Memory Adapter](ready/0344-modules-memory-tool-specs-without-store.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1` **после #0282**: описание строится без экземпляра хранилища. [Нативный A/B](reports/wave94-modules-memory-tool-descriptors.md) 5/5 до, 6/6 после, дескрипторы и ответы совпали побайтно. SQLite по-прежнему открывается при запуске воркера. Применять вместо W82-кандидата, не вместе с ним.
- [#0345 Проверка лицензий](ready/0345-desktop-prune-git-admin-from-license-scan.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: служебные данные `.git` больше не считаются исходниками. [69/69 тестов](reports/wave94-license-source-scope.md) отдельно и после #0343; на Python 3.12 в синтетическом дереве 516 → 0 обходов внутри `.git`.
- [#0346 Чтение проекта](ready/0346-core-workspace-get-project-root.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: GET удерживает только путь, а не всю сессию. [Нативная проверка](reports/wave94-core-workspace-get-owner.md) воспроизвела удержание до правки; 2/2 после. Уже принятое чтение не изменилось, новое без сессии отклоняется.
- [#0347 Запрос OpenAI](ready/0347-modules-openai-index-only-freeform-call-ids.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: индекс хранит только freeform-вызовы, а переиспользование идентификатора обрабатывается как раньше. [13/13 целевых тестов](reports/wave94-openai-request-freeform-index.md) на обеих версиях; 74 898 сравнений входной истории, без запросов к провайдеру.
- [#0348 Context](ready/0348-extensions-context-popup-borrow-mounted-tree.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: закрытый попап освобождает дерево виджетов. [Проверка с реальным SDK](reports/wave94-extensions-context-popup-owner.md): исходник удерживал дерево; после 6/6 с фикстурой и 5/5 штатных, JSON отображения идентичен.

Отдельно: [кандидат для меню моделей Codex](candidates/desktop-codex-model-menu-action-projection.patch) копирует только нужные действию поля. [Изолированная проверка](reports/wave94-desktop-codex-model-menu.md) прошла, нативное меню ещё не проверено.


### Wave 95: Files, анализ журнала и подготовка Desktop

- [#0349 Files](ready/0349-extensions-files-forget-panel-on-view-rebind.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: когда адрес окна переключается с панели на другое представление, старый снимок строк освобождается. Соседняя панель продолжает владеть своими данными. [56/56 штатных тестов и сравнение SDK](reports/wave95-extensions-files-panel-rebind.md).
- [#0350 Анализ журнала](ready/0350-core-analysis-read-own-store-only.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: чтение хранит только хранилище, а не AppServer сессии. [3/3 нативных тестов после исправления](reports/wave95-core-analysis-store-owner.md); ответ и журнал не изменились. Нативная проверка поверх +35; патч строго применим и на чистой базе.
- [#0351 Хвост JSONL](ready/0351-modules-jsonl-borrow-bounded-display-tail.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: парсер работает с нужным срезом буфера без сдвига байтов. [13/13 тестов до и после](reports/wave95-modules-jsonl-display-tail.md); границы чтения не менялись.
- [#0352 Запрос Anthropic](ready/0352-modules-anthropic-collect-system-in-message-pass.patch), Modules на той же базе: системные фрагменты собираются в основном обходе сообщений. [Сравнение полного JSON и ошибок](reports/wave95-anthropic-system-message-pass.md); кэш и сериализация сохраняются.

Отдельно: [кандидат вставки вложений](candidates/desktop-attachment-paste-borrowed-text-check.patch) не создаёт копию текста для выбора получателя вставки. [Изолированная проверка](reports/wave95-desktop-borrowed-clipboard-routing.md) прошла, нативный Desktop не запускался.

Дополнительно проверены [совместимость наложения пяти патчей Modules](reports/wave95-modules-five-patch-apply.md) и [графические зависимости Desktop](reports/wave95-desktop-gui-preflight.md): 14/14 `pkg-config` на отдельном стенде, не полный Portable и не проверка окна.

### Wave 96: подготовка данных локальной модели и статистики

- [#0353 Локальная Fake-модель](ready/0353-modules-fake-select-latest-input-once.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: один поиск последнего входа без лишней копии текста. [7/7 изолированных нативных тестов](reports/wave96-fake-latest-input.md) до и после, 222 222 ответа совпали после нормализации случайных ID; совместимость с #0195 проверена.
- [#0354 Usage](ready/0354-extensions-usage-summary-by-snapshot.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: итоги считаются один раз для того же снимка. [8/8 штатных тестов и проверка SDK](reports/wave96-extensions-usage-summary-by-snapshot.md), 15 кадров JSON совпали побайтно. **#0132 пересекается**: переносите его подписи в новую функцию `render_summary`, как проверено в отчёте.

Отдельно: [кандидат Core](candidates/core-config-dont-group-active-as-inactive.patch) исключает активного провайдера до группировки неактивных. [Изолированное сравнение](reports/wave96-core-config-inactive-groups.md) прошло, нативный Core не собран. [Нативный план Desktop](reports/wave96-desktop-codex-clipboard-acceptance.md) разделяет синтетический Codex и вставку в обычном чате; это не отчёт о запуске.

### Wave 97: строки вложений и срок жизни данных Plan

- [#0355 Форматирование FileRef](ready/0355-modules-render-file-reference-with-exact-capacity.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: строка для UTF-8 пути собирается без роста буфера, для остальных путей прежнее форматирование. [2/2 точных изолированных тестов](reports/wave97-file-reference-wire-render.md) и 130 совпавших JSON-блоков.
- [#0356 Plan](ready/0356-extensions-plan-release-unused-projection-source.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: неиспользуемые части исходных аргументов освобождаются до построения строк. [24/24 штатных изолированных проверок](reports/wave97-extensions-plan-drop-input-owners.md), 28/28 с четырьмя предыдущими совместимыми патчами.

Отдельно: [кандидат холодного снимка SQLite](candidates/modules-sqlite-snapshot-move-decoded-records.patch) забирает уже разобранные записи без копий. [Изолированная проверка](reports/wave97-modules-sqlite-owned-snapshot.md) прошла; целевые тесты всего пакета пока не запускались.

Отдельно: [проверка заглушки окна Codex](reports/wave97-desktop-codex-window-gate.md) готова, но изолированное окно не запустилось. Кандидат меню в готовую серию не включён.

### Wave 98: снимок SQLite, каталог Core и нативный обмен

- [#0357 SQLite](ready/0357-modules-sqlite-snapshot-move-decoded-records.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: холодный снимок забирает разобранные сообщения вместо глубокого копирования. [4/4 до и после](reports/wave98-modules-sqlite-owned-snapshot-native.md); страницы, отпечатки и приоритет ошибок сохранены. Применять вместо одноимённого кандидата.
- [#0358 Каталог Core](ready/0358-core-config-dont-group-active-as-inactive.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: активный провайдер исключается раньше из списка остальных. [5/5 с исправлением](reports/wave98-core-config-inactive-groups-native.md), включая два HTTP-сценария. Применять вместо одноимённого кандидата.
- [#0359 Тесты расширений с `-j`](ready/0359-desktop-keep-extension-conformance-with-jobs.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: лимит параллельных задач больше не снимает проверку протокола. [65/65 Python-тестов](reports/wave98-extension-conformance-jobs.md) и 66/66 после #0333; Cargo и CI не запускались.
- [#0360 Pi](ready/0360-modules-isolate-pi-response-metadata.patch), Modules на указанной выше базе: преобразование ответа вынесено из адаптера и не создаёт временные метаданные для уже непрозрачного блока. [Node A/B и 88 572 совпадения](reports/wave98-pi-response-metadata.md), не целый Pi runtime.
- [#0361 SDK бейджей](ready/0361-extensions-sdk-badge-borrow-error-lines.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: строки ошибок передаются сериализатору без копии. [103/103 штатных тестов SDK](reports/wave98-extensions-sdk-badge-error-lines.md), три общих кадра JSON совпали.

Отдельно: [кандидат проверок пустого поля](candidates/desktop-borrow-rope-for-empty-input-checks.patch) читает только длину буфера, [изолированная проверка](reports/wave98-desktop-borrow-input-size.md) не заменяет тест событий в окне. [Отчёт сборки приложения и попытки Xvfb](reports/wave97-desktop-app-and-xvfb.md) фиксирует готовый ELF; меню не проверено на этом стенде.

### Wave 99: счётчики, ключи каталога и поток событий

- [#0362 JS OpenCode](ready/0362-modules-opencode-read-usage-counters-once.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: счётчики разбираются один раз с теми же отказами. [322 109 совпадений и целевой Node A/B](reports/wave99-opencode-usage-counters.md), Rust Go не затронут.
- [#0363 Кэш каталога](ready/0363-modules-share-catalog-cache-locators.patch), Modules на той же базе: таблица и очередь делят ключ, порядок вытеснения прежний. [20/20 нативных тестов до и после](reports/wave99-modules-catalog-locators.md); удерживаемые запросы памяти уменьшились на синтетических данных.
- [#0364 TPS](ready/0364-extensions-tps-compare-finish-before-model.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: старая ветка сначала отсеивает строки по времени, затем читает модель. [10/10 штатных, 2/2 процессных и 12 288 совпадений](reports/wave99-extensions-tps-winner.md); текущий одно-строчный API не менялся.
- [#0365 Ревизии сборки](ready/0365-desktop-preflight-exact-source-pins.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: незакреплённые или неверные `rev` в pinned-сборке отклоняются до Git. [68/68 тестов](reports/wave99-exact-source-pin-preflight.md), 70/70 поверх #0323/#0331/#0334, без внешнего CI.
- [#0366 SSE Core](ready/0366-core-sse-release-session-after-start.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: после подключения поток удерживает только нужную подписку, а не сессию. [4/4 нативных тестов](reports/wave99-core-sse-retired-session-owner.md); изначальное удержание воспроизведено, кадр Shutdown и EOF остались прежними.

Отдельно: [кандидат пустого результата поиска](candidates/desktop-session-search-skip-no-hit-forest.patch) не строит дерево чатов, если заголовки не совпали; сначала нужен #0316. [Изолированные проверки](reports/wave99-desktop-empty-session-search.md) прошли, Desktop и окно не запускались.

### Wave 100: выбор модели и ранняя проверка сборки

- [#0367 Node для Portable](ready/0367-desktop-preflight-hook-node-before-portable-work.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: требование Node для Modules проверяется до получения исходников, копирования и сборки. [118/118 Python-тестов](reports/wave100-portable-node-preflight.md), 119/119 после #0196/#0253/#0343; CI и Cargo не запускались.
- [#0368 Список моделей](ready/0368-extensions-model-picker-lazy-reasoning-options.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: список не перебирает все настройки рассуждения, если их не показывает. [26/26 штатных тестов](reports/wave100-extensions-model-picker-lazy-reasoning.md), 27/27 вместе с #0171, 8 192 совпавших ответа JSON.

Отдельно: [чтение поколения в Modules](candidates/modules-open-storage-control-head.patch) валидирует квитанции, но не строит из них карту ([доказательство](reports/wave100-modules-open-control-head.md)); [проекция `/usage/latest` в Core](candidates/core-latest-usage-serialize-borrowed-row.patch) сериализует заимствованную строку, для применения нужен #0174 ([доказательство](reports/wave100-core-latest-usage-borrow.md)). Обе правки пока ждут нативных проверок пакета.

### Wave 101: подтверждение поиска и узкие проверки метаданных

- [#0369 Пустой результат поиска](ready/0369-desktop-session-search-skip-no-hit-forest.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b` **после #0316**: не строит дерево при отсутствии совпадений. [21/21 нативных проверок до и после](reports/wave100-desktop-no-hit-native-ab.md), включая путь к найденному потомку и архив. Чистое построение списка, не нативное окно. Вместо одноимённого кандидата.
- [#0370 Поколение сессии](ready/0370-modules-open-storage-control-head.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: квитанции удаления проверяются без построения карты. [47/47 нативных тестов](reports/wave101-modules-open-control-head-native.md) на каждой стороне; проверки формата и поколения прежние. Вместо одноимённого кандидата.
- [#0371 Последний расход](ready/0371-core-latest-usage-serialize-borrowed-row.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` **после #0174**: ответ сериализует одну заимствованную запись. [2/2 нативных теста](reports/wave101-core-latest-usage-borrow-native.md), включая HTTP. Вместо одноимённого кандидата.
- [#0372 Ошибка панели](ready/0372-extensions-panel-borrow-visual-error.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: сериализатор получает текст по ссылке, соседняя панель его не видит. [103/103 штатных тестов](reports/wave101-extensions-panel-visual-error.md) отдельно и после #0361; кадры JSON совпадают.
- [#0373 Версия Desktop](ready/0373-desktop-run-version-without-ready-runtime.patch), Desktop на указанной выше базе: отдельный `--version` не требует готового Core, обычный запуск прежний. [65/65 тестов раннера](reports/wave101-run-version-without-portable.md), 69/69 после #0332/#0333/#0359; настоящий Cargo для этого гейта не запускался.
- [#0374 Подсказки расхода](ready/0374-modules-defer-opaque-estimate-decoding.patch), Modules на указанной выше базе: метаданные разбираются только при первом непрозрачном сообщении. [10/10 нативных тестов до и после](reports/wave101-opaque-usage-hints.md), 93 620 совпавших снимков.

### Wave 102: меньше проходов по строкам и историям

- [#0375 Diff Desktop](ready/0375-desktop-diff-project-rows-once.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: четыре обхода строк сведены в один. [15/15 прямых нативных тестов](reports/wave102-desktop-diff-project-rows-once.md) до и после, 19 531 совпавшая проекция.
- [#0376 Фильтр Anthropic](ready/0376-modules-anthropic-dsml-suffix-once.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: на границе фрагмента проверяется один возможный хвост маркера. [26 956 сравнений и 8 918 потоковых сценариев](reports/wave102-anthropic-dsml-suffix.md) совпали, сетевой слой и диспетчеризация не менялись.
- [#0377 Страница истории](ready/0377-modules-display-forward-cursor-reuse-reader.patch), Modules на той же базе: при скачке вперёд по неизменной временной истории чтение не начинается заново. [4 штатных и 2 диагностических теста](reports/wave102-modules-display-forward-cursor.md) до и после, 211 → 11 разборов в одном контрольном сценарии.
- [#0378 Публикация Portable](ready/0378-desktop-preflight-pending-package-backup.patch), Desktop на той же базе: если остался `Proteus.previous`, упаковщик сообщает об этом до сборки. [34/34 теста](reports/wave102-desktop-pending-package-backup.md), 35/35 на проверенном стеке; финальная проверка сохранена.
- [#0379 Git-граф](ready/0379-extensions-git-free-lane-lower-bound.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: поиск свободной дорожки больше не идёт с нуля. [5/5 тестов в четырёх сборках](reports/wave102-extensions-git-free-lane.md) и 3 075 одинаковых раскладок с #0340 и без него.
- [#0380 Контекстная телеметрия](ready/0380-core-share-known-session-telemetry-scope.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b` **после #0245 и #0259**: при известном UUID подсказка каталога не дублирует разбор того же неизменного журнала. [6/6 нативных проверок](reports/wave102-core-known-session-telemetry.md); разные журналы, UUID и путь без UUID остаются раздельными.


### Wave 103: меньше временных данных при выборе и чтении

- [#0381 Пустая панель](ready/0381-desktop-tab-placeholder-one-walk.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: правило выбора обходит дерево панелей один раз. [79/79 прямых нативных тестов](reports/wave103-desktop-tab-placeholder-one-walk.md) до и после, 2 560 решений совпали.
- [#0382 OpenCode Go](ready/0382-modules-go-scan-catalog-modalities-in-place.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: поддержка изображений определяется без временного списка, ошибки не пропускаются. [6/6 тестов и 1 155 совпавших каталогов](reports/wave103-modules-go-catalog-modalities.md).
- [#0383 Проверка расширений](ready/0383-desktop-preflight-extension-wire-contract.patch), Desktop на той же базе: несовместимая пачка отклоняется до Cargo при автоматической проверке протокола. [58/58 Python-тестов](reports/wave103-desktop-preflight-extension-wire.md), 69/69 на проверенном стеке; финальный wire-тест остался.
- [#0384 Quota](ready/0384-extensions-quota-borrow-labels.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: текст тарифа и баланса заимствуется до сборки подписи. [13/13 прямых нативных тестов](reports/wave103-extensions-quota-borrow.md) до и после, 288 совпавших представлений.
- [#0385 Каталог сессий](ready/0385-modules-catalog-fixed-file-stamps.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: три отметки файлов имеют фиксированный размер, временные сравнения не выделяют буфер. [153/153 до и после](reports/wave103-modules-catalog-fixed-file-stamps.md); четыре чтения V1-кэша между версиями сохранили байты и ответ на JSONL/SQLite.
- [#0386 Сохранение профиля](ready/0386-core-config-save-borrow-model-presets.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: проверки сравнивают каталог моделей без промежуточной копии. [54/54 нативных тестов](reports/wave103-core-config-save-borrow-model-presets.md) на точном совместном стеке #0286/#0342; самостоятельное наложение тоже проверено.


### Wave 104: меньше копий в навигации, хранилище и проверках

- [#0387 Навигация в дереве](ready/0387-desktop-tree-navigation-one-direction.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: вторая сторона проверяется только при промахе в выбранном направлении. [73 725 нативных сравнений](reports/wave104-desktop-tree-navigation.md) на каждой версии; проверка чистого метода, не окно.
- [#0388 Снимок хранилища](ready/0388-modules-move-owned-fold-snapshots.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: Current и DisplayResume передают готовый буфер наблюдений вместо копии. [153/153 штатных нативных тестов](reports/wave104-modules-move-owned-fold-snapshots.md) до и после.
- [#0389 Стенд сборки](ready/0389-desktop-stream-build-cost-log.patch), Desktop на той же базе: лог анализируется за один проход уже после остановки таймера. [Контрольный тест и синтетический лог](reports/wave104-desktop-stream-build-cost-log.md); настоящая сборка Portable не измерялась.
- [#0390 Манифесты плагинов](ready/0390-core-manifest-snapshot-unknown-only.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: для обработки копируются только неизвестные ключи. [4/4 нативных теста](reports/wave104-core-manifest-snapshot-unknown-only.md), 145 совпавших случаев; порядок диагностики и правила допуска сохранены.
- [#0391 Иконки файлов](ready/0391-extensions-sdk-compile-file-icon-catalog.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: SDK не разбивает заново каталог расширений. [1 524 совпавших имени](reports/wave104-extensions-sdk-file-icons.md), сохранены Unicode и приоритет специальных имён.
- [#0392 OpenAI Compact](ready/0392-modules-openai-compact-skip-discarded-schema.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: не копирует схему, которую запрос всё равно удалит. [80 совпавших тел или ошибок](reports/wave104-modules-openai-compact-skip-schema.md), порядок JSON-полей и Complete не изменились.


### Пачка #0393–#0398

- [#0393 Черновики вопросов](ready/0393-desktop-group-question-drafts.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: состояние одного запроса собрано в одной карте, тёплый поиск поля не копирует ключи. [3/3 до и после](reports/wave105-desktop-group-question-drafts.md) в изолированном тесте с подстановками GPUI; окно не проверялось.
- [#0394 Каталог сессий](ready/0394-modules-catalog-load-facts-before-fresh-descriptor.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: меньше копий дескриптора на попадании в дисковый индекс. [153/153 нативных тестов](reports/wave105-modules-catalog-load-facts.md) до, после и в серии. Если уже применены #0363, #0370, #0385, #0388, используйте [адаптацию](diagnostics/wave105-catalog-load-facts/over-0363-0370-0385-0388.patch) **вместо** обычного патча.
- [#0395 Завершение потока Anthropic](ready/0395-modules-anthropic-no-terminal-retain.patch), Modules на той же базе: не ищет вызовы инструментов в списке, где их не может быть. [39 проверок и 336 сравнений](reports/wave105-modules-anthropic-terminal.md), без запросов к провайдеру.
- [#0396 Символы Portable](ready/0396-desktop-readelf-original-once.patch), Desktop на той же базе: один вызов `readelf` вместо двух на исходный ELF. [7/7 проверок](reports/wave105-desktop-readelf-original-once.md) отдельно и поверх #0343, итоговые байты ELF и файла символов совпали.
- [#0397 Контейнеры SDK](ready/0397-extensions-sdk-move-owned-controls.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: передают готовые виджеты без повторной сборки вложенного JSON. [103/103 тестов, 104/104 поверх #0157](reports/wave105-extensions-sdk-move-owned-controls.md), 90 побайтных сравнений.
- [#0398 Полная история по HTTP](ready/0398-core-encode-cold-http-history-from-pages.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: собирает JSON из проверенных страниц без второго полного представления истории. [54 целевых проверки прошли](reports/wave105-core-encode-cold-http-history.md); два существующих сбоя `/resume/stream` совпали с точной чистой базой.


### Пачка #0399–#0404

- [#0399 Кэш высот](ready/0399-desktop-height-map-reuse-single-span-join.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: вместо временного дерева на каждый диапазон использует существующее объединение. [13/13 штатных проверок до и после; 2500 сравнений операций](reports/wave106-desktop-height-map-single-span.md).
- [#0400 SQLite](ready/0400-modules-sqlite-compare-final-digest.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: та же проверка отпечатка снимка без временной строки. [153/153 тестов до и после](reports/wave106-modules-sqlite-final-digest.md).
- [#0401 Сводка контекста](ready/0401-modules-codex-summary-drop-wire-before-render.patch), Modules на той же базе: освобождает исходный JSON до сборки сводки. [309 совпавших ответов и ошибок](reports/wave106-modules-summary-drop-wire.md).
- [#0402 Архив Portable](ready/0402-desktop-portable-reuse-archive-version.patch), Desktop на той же базе: берёт версию из уже проверенного манифеста. [46/46 проверок, 48/48 в серии](reports/wave106-desktop-portable-archive-version.md), без полной поставки.
- [#0403 Кадр clipboard](ready/0403-extensions-sdk-borrow-clipboard-text.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: передаёт текст в сериализатор без копирования. [103/103 тестов и 10 идентичных кадров stdout](reports/wave106-extensions-sdk-borrow-clipboard.md).
- [#0404 Поток модели](ready/0404-core-model-stream-present-only-visible-turn.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: упаковка событий включается только для видимого хода и не удерживает привязку модели целиком. [37/37 нативных тестов](reports/wave106-core-model-stream-visible-turn.md).


### Пачка #0405–#0410

- [#0405 Панель действий](ready/0405-desktop-dock-skip-unneeded-fresh-request-scan.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: поиск нового запроса пропускается, когда текущий остаётся открыт. [1 395 372 совпавших перехода](reports/wave107-desktop-dock-fresh-scan.md).
- [#0406 Строка JSONL](ready/0406-modules-jsonl-reuse-inline-buffer.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: повторно использует выделенный буфер при записи inline. [153/153 тестов; 40 файлов совпали побайтно](reports/wave107-modules-jsonl-inline-buffer.md).
- [#0407 Справка тестов](ready/0407-desktop-cargo-help-without-setup.patch), Desktop на той же базе: отдельные `-h` и `--help` не подготавливают сборку. [28/28 отдельно, 34/34 в серии](reports/wave107-desktop-cargo-help.md).
- [#0408 Статистика Usage](ready/0408-extensions-usage-lazy-price-counter.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: счётчик записи кэша считывается только при известном тарифе. [568 совпавших сводок; 8/8 и 9/9 тестов](reports/wave107-extensions-usage-lazy-price-counter.md).
- [#0409 Список и поиск файлов](ready/0409-core-workspace-borrow-row-basename.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: имя строки заимствуется из уже имеющегося пути. [15/15 нативных проверок](reports/wave107-core-workspace-borrow-row-name.md), JSON не меняется.
- [#0410 HTTP-ответ Anthropic](ready/0410-modules-anthropic-drop-http-wire-body.patch), Modules на той же базе: после разбора освобождает исходный текст до сборки результата. [328 совпавших ответов и ошибок](reports/wave107-modules-anthropic-http-wire-body.md); вариант для SSE сознательно отклонён.


### Пачка #0411–#0416

- [#0411 Открытие вкладок](ready/0411-desktop-open-tab-reuse-pane-snapshot.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: маршрутизация переиспользует ссылки на панели и один снимок их геометрии. [78/78 штатных тестов и 20 480 сравнений](reports/wave108-desktop-open-tab-snapshot.md).
- [#0412 Префикс снимка](ready/0412-modules-adopt-validated-snapshot-records.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: временная свёртка получает декодированные записи без глубоких копий. [153/153 тестов и точный A/B JSONL и SQLite](reports/wave108-modules-snapshot-prefix-ownership.md).
- [#0413 Подготовка vendor-тестов](ready/0413-desktop-batch-vendor-host-manifest.patch), Desktop на той же базе: в `--prepare-only` манифест Desktop читается один раз на команду, не на пакет. [7/7 проверок](reports/wave108-desktop-vendor-host-manifest.md).
- [#0414 Числовые подписи](ready/0414-extensions-sdk-exact-number-caption.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: меньше временных строк при форматировании чисел. [21 128 совпавших подписей, 6 кадров реальных процессов](reports/wave108-extensions-sdk-exact-number-caption.md).
- [#0415 Каталог OpenCode Go](ready/0415-modules-open-code-go-own-validated-catalog.patch), Modules на той же базе: сохраняет валидированный каталог, вместо того чтобы копировать и выбрасывать его при открытии локального снимка. [A/B тесты и компромисс в ветке обновления](reports/wave108-modules-go-own-catalog.md). За #0177 и #0382 используйте [адаптацию](diagnostics/wave108-go-own-catalog/stacked-after-0177-0382.patch) **вместо** обычного патча.
- [#0416 Граф Mermaid](ready/0416-core-mermaid-dedup-edges-before-format.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: отбрасывает дубли рёбер до форматирования. [9/9 нативных проверок, 8/8 с #0160](reports/wave108-core-mermaid-dedup-edges.md). Меньше временных строк, но ключи коротких графов могут суммарно занимать больше байтов.


### Пачка #0417–#0422

- [#0417 Поиск настроек](ready/0417-desktop-settings-search-reuse-description-buffer.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: использует общий буфер описаний с прежней Unicode-обработкой. [50 626 совпавших результатов](reports/wave109-desktop-settings-search-buffer.md).
- [#0418 Чтение вложений](ready/0418-modules-small-object-read-size-hint.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: заранее резервирует место для небольших файлов, не меняя проверки. [153/153 тестов и 24 одинаковых ответа](reports/wave109-modules-small-object-read.md).
- [#0419 Portable smoke](ready/0419-desktop-reuse-portable-smoke-client.patch), Desktop на той же базе: локальная проверка использует один HTTP-клиент на запуск. [6/6 проверок и 7 одинаковых запросов](reports/wave109-desktop-reuse-smoke-client.md).
- [#0420 Кэш Mermaid](ready/0420-extensions-mermaid-cache-count-evictions-once.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: суммирует размеры один раз перед несколькими вытеснениями, не меняя порядок и пределы. [13/13 тестов](reports/wave109-extensions-mermaid-cache-evictions.md).
- [#0421 Запросы Anthropic](ready/0421-modules-anthropic-move-tool-schema.patch), Modules на той же базе: переносит схему инструмента, вместо того чтобы её копировать. [641 совпавший случай на каждом наборе](reports/wave109-modules-anthropic-move-tool-schema.md). Если уже наложены #0352 и #0410, используйте [вариант для серии](diagnostics/wave109-anthropic-schema/stacked-after-0352.patch) **вместо** обычного патча.
- [#0422 CLI Core](ready/0422-core-repl-write-borrowed-answer-chunks.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: печатает заимствованные фрагменты ответа, сохраняя границы и паузы. [5/5 нативных тестов](reports/wave109-core-repl-borrowed-chunks.md).


### Пачка #0423–#0428

- [#0423 Боковая панель](ready/0423-desktop-sidebar-stop-at-row-budget.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: останавливает подсчёт строк на превышении нужного лимита. [12 800 совпавших переходов](reports/wave110-desktop-sidebar-row-budget.md).
- [#0424 Контекст до хода](ready/0424-modules-stop-prior-context-projection-at-turn.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: перестаёт собирать выдачу на нужной границе, продолжая проверять весь журнал. [153/153 тестов, парный прогон JSONL/SQLite](reports/wave110-modules-prior-context-projection.md).
- [#0425 Замер терминала](ready/0425-desktop-split-terminal-rollup-once.patch), Desktop на той же базе: один раз разбивает `smaps_rollup` на строки для PSS и Swap. [4 целевые проверки](reports/wave110-desktop-terminal-rollup.md); полный тест очистки не считался пройденным.
- [#0426 Ошибки OpenAI](ready/0426-modules-lazy-openai-error-fallback.patch), Modules на той же базе: не строит запасной текст, если сообщение уже есть; переносит готовый запасной текст вместо копирования. [148 сравнений диагностики](reports/wave110-modules-openai-error-fallback.md).
- [#0427 Подпись Context](ready/0427-extensions-context-format-footer-directly.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: формирует одну подпись без промежуточного списка строк. [480 совпавших виджетов, 5/5 отдельно и 9/9 в серии](reports/wave110-extensions-context-footer.md).
- [#0428 Снимок каталога Core](ready/0428-core-share-model-catalog-snapshot.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: кэш и запись делят неизменяемый снимок, внешний API сохраняет владение. [10/10 нативных тестов](reports/wave110-core-model-catalog-share-snapshot.md).


### Пачка #0429–#0434

- [#0429 Список путей в карточке](ready/0429-desktop-tool-path-direct-preview.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: форматирует сразу в итоговую строку. [9 000 побайтных сравнений, совместимость с #0213](reports/wave111-desktop-tool-path-preview.md).
- [#0430 Метаданные сессии](ready/0430-modules-read-metadata-move-etag.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: передаёт готовый ETag в ответ без копии. [153/153 тестов](reports/wave111-modules-read-metadata-etag.md).
- [#0431 Стенд истории](ready/0431-desktop-filter-durable-history-paths-first.patch), Desktop на той же базе: отбирает журнал и вложения до проверки типа файла. [18/18 проверок, набор файлов и хеши те же](reports/wave111-desktop-durable-history-filter.md).
- [#0432 Поток Fake](ready/0432-modules-fake-stream-split-lazily.patch), Modules на той же базе: нарезает ответ по мере чтения потока. [60 сравнений, 7 тестов отдельно и 9 в серии](reports/wave111-modules-fake-lazy-stream.md). Если уже наложены #0195 и #0353, используйте [адаптацию](diagnostics/wave111-fake-stream/stacked-after-0195-0353.patch) **вместо** основного патча.
- [#0433 Дополнительные настройки модели](ready/0433-extensions-model-extra-values-one-pass.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: читает уже имеющиеся значения строк без повторных проходов. [2 048 совпавших виджетов, 26 тестов отдельно и 27 в серии](reports/wave111-extensions-model-extra-values.md).
- [#0434 Одиночная оценка контекста](ready/0434-core-context-single-estimate-no-history-index.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: одна оценка не требует строить индекс истории; несколько работают как прежде. [14/14 нативных проверок](reports/wave111-core-context-single-estimate.md).


### Пачка #0435–#0440

- [#0435 Подпись инструмента](ready/0435-desktop-tool-headline-skip-hidden-long-line.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: не читает скрытый хвост, когда видимый префикс уже определён. [32 040 сравнений, совместимость с #0213 и #0429](reports/wave112-desktop-tool-headline.md).
- [#0436 Карта вложений истории](ready/0436-modules-share-display-snapshot-blob-inventory.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: передаёт уже собранную карту после записи каталога, не клонируя её. [153/153 штатных тестов отдельно и в серии](reports/wave112-modules-display-snapshot-inventory.md); [вариант для #0363/#0370/#0385/#0388/#0394](diagnostics/wave112-display-snapshot/over-0363-0370-0385-0388-0394.patch) применяется **вместо** основного.
- [#0437 Проверка диагностического снимка](ready/0437-desktop-stream-native-copy-receipt.patch), Desktop на той же базе: сравнивает файл и считает SHA-256 блоками, не загружая целиком. [Три целевые проверки, синтетические отчёты совпали](reports/wave112-desktop-native-copy-receipt.md).
- [#0438 Строка Files](ready/0438-extensions-files-row-exact-absolute-path.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: собирает готовый путь за одно выделение. [1 100 сравнений, 56/56 отдельно и 58/58 в серии](reports/wave112-extensions-files-row-path.md).
- [#0439 Метаданные Responses](ready/0439-modules-responses-build-final-metadata-map.patch), Modules на той же базе: объединяет профиль и запрос сразу в итоговый JSON. [647 совпавших случаев](reports/wave112-modules-responses-metadata.md); за #0347/#0392 используйте [вариант для серии](diagnostics/wave112-responses-metadata/stacked-after-0347-0392.patch) **вместо** основного.
- [#0440 События активности SSE](ready/0440-core-sse-share-session-activity-frame.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: читатели одной публикации делят её сериализованный буфер. [5/5 нативных тестов](reports/wave112-core-sse-share-activity-frame.md); JSON создаётся только при чтении.


### Пачка #0441–#0446

- [#0441 Слияние настроек каталога](ready/0441-desktop-settings-index-catalog-merge.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: один индекс имён и путей вместо повторных поисков. [15 000 совпавших результатов и предупреждений](reports/wave113-desktop-settings-index-catalog-merge.md).
- [#0442 Общие блоки JSONL](ready/0442-modules-reuse-shared-jsonl-block-cursor.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: переиспользует буфер ссылки на следующий блок. [153/153 штатных тестов](reports/wave113-modules-shared-jsonl-cursor.md).
- [#0443 SVG-стенд](ready/0443-desktop-reuse-native-svg-corpus.patch), Desktop на той же базе: валидирует квитанции по эталону текущего запуска, не пересчитывая его. [7/7 тестов](reports/wave113-desktop-reuse-native-svg.md).
- [#0444 Подпись TPS](ready/0444-extensions-tps-localize-decimal-in-place.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: локализует разделитель в уже отформатированной строке. [300 090 чисел и 179 виджетов совпали](reports/wave113-extensions-tps-decimal.md).
- [#0445 Поля Responses include](ready/0445-modules-openai-include-from-tool-encoding.patch), Modules на той же базе: выставляет признаки при кодировании инструментов без временного дерева. [1 344 совпавших сценария](reports/wave113-modules-openai-include-flags.md); за #0347/#0392/#0439 используйте [вариант для серии](diagnostics/wave113-openai-include/stacked-after-0347-0392-0439.patch) **вместо** основного.
- [#0446 Список веток Git](ready/0446-core-git-branches-encode-borrowed-metadata.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: кодирует JSON из заимствованных строк. [11/11 нативных тестов в обеих формах](reports/wave113-core-git-branches-borrowed-metadata.md). Если наложен #0346, используйте [адаптацию](diagnostics/wave113-core-git-branches/stacked-after-0346.patch) **вместо** основного патча.


### Пачка #0447–#0452

- [#0447 Бюджет страницы истории](ready/0447-desktop-history-stop-charging-over-budget-page.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: прекращает подсчёт после превышения лимита, сохраняет число строк. [20 000 совпавших переходов](reports/wave114-desktop-history-bounded-charge.md).
- [#0448 Сводки Codex](ready/0448-modules-compactor-borrow-summary-prefix.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: распознаёт префикс без создания строки. [57/57 отдельно и 59/59 в серии](reports/wave114-modules-compactor-summary-prefix.md).
- [#0449 Проверка smoke-отчёта](ready/0449-desktop-preflight-release-smoke-digest.patch), Desktop на той же базе: отбрасывает некорректный формат SHA-256 до копирования архива. [4/4 проверки, сверка реального хеша сохранена](reports/wave114-desktop-release-smoke-digest.md).
- [#0450 Бюджеты OpenCode Go](ready/0450-modules-go-project-budget-rows-while-parsing.patch), Modules на той же базе: преобразует записи по одной, не удерживая весь промежуточный список. [879 совпавших результатов и ошибок](reports/wave114-modules-go-budget-rows.md).
- [#0451 Отчёт prompt replay](ready/0451-core-cli-format-human-replay-in-one-buffer.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: только текстовое форматирование в одном буфере. [192 сравнения и 3/3 нативных тестов](reports/wave114-core-cli-human-replay.md); JSON и запуск не менялись.
- [#0452 Кэш Markdown](ready/0452-extensions-markdown-borrow-unchanged-renderer-languages.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477` **после #0278** (совместим с #0299): для неизменного текста сравнивает список языков без копии. [66/66 и 67/67 в серии, совпали результаты и кадры](reports/wave114-extensions-markdown-renderer-languages.md).


### Пачка #0453–#0458

- [#0453 Строки в настройках](ready/0453-desktop-settings-format-lines-without-slice-vector.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: формирует текст списка без промежуточного вектора ссылок. [12 676 совпавших сравнений](reports/wave115-desktop-settings-format-lines.md).
- [#0454 Кандидаты DisplayTail](ready/0454-modules-cap-retained-display-tail-candidates.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: хранит только кандидатов, которых может использовать выборка. Проверки всего окна сохранены. [153/153 отдельно и в серии](reports/wave115-modules-display-tail-candidates.md).
- [#0455 Лог стенда истории](ready/0455-desktop-stream-native-history-traces.patch), Desktop на той же базе: разбирает итоговый trace потоково. [18/18 тестов, 19/19 после #0431](reports/wave115-desktop-native-history-traces.md).
- [#0456 Частичный список веток](ready/0456-extensions-git-branch-inventory-truncated-display.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: использует существующий флаг `truncated`, точнее сообщает о неполной выдаче. [72/72 и 75/75 в серии](reports/wave115-extensions-truncated-branch-inventory.md). Это проверенная версия прежнего кандидата, не второй патч.
- [#0457 Итоговый текст обычного хода](ready/0457-modules-single-loop-retain-rendered-output.patch), Modules на той же базе: до подтверждения сохранения держит только видимый текст, а не копию полного ответа. [140/140 тестов и 20 точных сценариев](reports/wave115-modules-single-loop-rendered-output.md).
- [#0458 Предупреждения CLI](ready/0458-core-cli-config-warning-no-extra-stats-or-strings.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: фильтрует имена до проверки метаданных и пишет сразу в итоговую строку. [9/9 нативных проверок отдельно и после #0144](reports/wave115-core-cli-config-warning.md).


### Пачка #0459–#0463

- [#0459 Применение темы](ready/0459-desktop-theme-skip-unused-contrast-report.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: не считает невостребованный отчёт о контрасте. [21 тема и 276 записей отчёта совпали](reports/wave116-desktop-theme-contrast.md).
- [#0460 Поиск по JSONL-памяти](ready/0460-modules-jsonl-memory-borrow-unmatched-text.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: заимствует текст до совпадения, сохраняя проверку и ошибки. [51 сравнение и 6/6 штатных тестов](reports/wave116-modules-jsonl-memory-recall.md).
- [#0461 Подготовка Zig](ready/0461-desktop-skip-unneeded-ghostty-manifest.patch), Desktop на той же базе: не читает манифест для пустого набора возможностей. [5 324 одинаковых решения, 33/33 тестов](reports/wave116-desktop-ghostty-manifest.md).
- [#0462 Настройки SDK](ready/0462-extensions-sdk-metric-badge-move-owned-choices.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: передаёт готовые варианты выбора без копирования. [103/103 и 104/104 в серии, 1 184 кадра совпали](reports/wave116-extensions-sdk-metric-settings.md). Это проверенный прежний кандидат.
- [#0463 Список модулей CLI](ready/0463-core-cli-move-module-manifests.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: переносит манифесты из одноразового каталога без клона. [2/2 нативных проверки, включая CLI без запуска модулей](reports/wave116-core-cli-module-manifests.md).


### Пачка #0464–#0469

- [#0464 Очередь композера](ready/0464-desktop-feedback-one-pass-queue-receipts.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: освобождает старые ID, когда сообщение уже показано сервером, сохраняя ожидание HTTP. [41 600 совпавших шагов](reports/wave117-desktop-feedback-receipts.md).
- [#0465 PNG-стенд](ready/0465-desktop-write-native-png-parts.patch), Desktop на той же базе: пишет чанки по частям, сохраняя CRC и SHA. [15 побайтно совпавших PNG и 4 проверки](reports/wave117-desktop-write-png-parts.md).
- [#0466 Профиль модели](ready/0466-modules-lazy-compaction-profile-default.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: явно заданная поддержка компактации не требует разбора URL. [2 652 совпавших результата и 9 тестов для каждой конфигурации](reports/wave117-modules-lazy-compaction-profile.md).
- [#0467 Значок Quota](ready/0467-extensions-quota-hide-metadata-only-badge.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477` **после #0194**: «Скрывать без данных» учитывает отличие метаданных от данных квоты. [16/16 тестов и 704 кадра](reports/wave117-extensions-quota-metadata-only.md). Проверенная версия прежнего кандидата, применять один раз.
- [#0468 Неглубокие метаданные SQLite memory](ready/0468-modules-sqlite-memory-borrow-shallow-metadata.patch), Modules на той же базе: не разбирает всю запись заново для неглубоких метаданных без чисел. [14/14 штатных тестов и A/B SQLite/JSON](reports/wave117-modules-sqlite-memory-shallow-metadata.md).
- [#0469 Короткий результат инструмента](ready/0469-core-format-short-structured-tool-results.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: форматирует один-два фрагмента без временного списка. [69 нативных проверок и 9 330 сравнений текста](reports/wave117-core-structured-tool-result-format.md).


### Пачка #0470–#0475

- [#0470 Подсказки в списке и дереве](ready/0470-desktop-defer-row-tooltip-ownership.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: проверяет заимствованный текст перед созданием подсказки. [99 372 сравнения и нативный SharedString без окна](reports/wave118-desktop-row-tooltip.md).
- [#0471 Каталог chat-spaces](ready/0471-desktop-reuse-chat-space-directory-entry-types.patch), Desktop на той же базе: использует тип обычного элемента из обхода, символические ссылки проверяет как прежде. [516 совпавших строк, 3/3 теста](reports/wave118-desktop-chat-space-directory-entry.md).
- [#0472 Короткий префикс инструкций](ready/0472-modules-render-small-instruction-prefix-without-list.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: два–четыре блока без временного вектора. [14/14 тестов, 4 974 сравнения тел](reports/wave118-modules-small-instruction-prefix.md).
- [#0473 Текст для компактации](ready/0473-modules-compactor-reuse-projected-user-text.patch), Modules на той же базе: локальная выборка не строит текст второй раз. [4 608 сравнений и 57/57 штатных тестов](reports/wave118-modules-compactor-projected-user-text.md).
- [#0474 Обновление Files](ready/0474-extensions-files-refresh-while-git-pending.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: строки обновляются, пока ответ Git ожидается. [12 прогонов нативного процесса, 57/57 отдельно и 59/59 в серии](reports/wave118-extensions-files-refresh-while-git.md). Это проверенная замена прежнего кандидата, не второй патч.
- [#0475 Текстовая карта топологии](ready/0475-core-topology-map-bound-module-scans.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: ищет модули в пределах отсортированной группы. [9/9 нативных проверок отдельно, 11/11 в серии](reports/wave118-core-topology-map-module-scans.md). После #0241/#0289 используйте [адаптацию](diagnostics/wave118-topology-map/after-0241-and-0289.patch) **вместо** основного патча.


### Пачка #0476–#0480

- [#0476 Поиск бейджа при перетаскивании](ready/0476-desktop-drag-use-borrowed-badge-lookup.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: ищет в существующем каталоге без двух временных списков. [50 000 сравнений поиска и 5 000 списков](reports/wave119-desktop-borrowed-badge-lookup.md).
- [#0477 Восстановление Launcher](ready/0477-desktop-launcher-skip-unchanged-preferences.patch), Desktop на той же базе: пропускает копирование настроек при неизменном выборе. [98 325 сравнений и 4/4 изолированных Rust-проверок](reports/wave119-desktop-launcher-unchanged-preferences.md), GUI не запускался.
- [#0478 Видимый текст Anthropic](ready/0478-modules-anthropic-reuse-display-sanitize-buffer.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: переиспользует буфер при тех же проходах и правилах очистки. [29/29 тестов и 5 134 сравнения](reports/wave119-modules-anthropic-display-buffer.md).
- [#0479 SQLite close](ready/0479-modules-defer-sqlite-cache-rebind-copy.patch), Modules на той же базе: копирует сводку только когда после закрытия нужен обновлённый индекс. [153/153 тестов и оба сценария SQLite](reports/wave119-modules-sqlite-rebind-copy.md); для уже наложенного стека используйте [адаптированный вариант](diagnostics/wave119-sqlite-rebind/over-previous-stack.patch) **вместо** основного.
- [#0480 Просмотр analysis](ready/0480-core-analysis-drop-unshown-journal-payloads.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: освобождает невидимые записи после полной проверки журнала. [3 нативных теста и точный A/B](reports/wave119-core-analysis-unshown-journal.md), формат выдачи и ревизия прежние.


### Пачка #0481–#0484

- [#0481 Подсказки параметров инструментов](ready/0481-desktop-tool-tooltip-borrow-json-keys.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: заимствованные JSON-ключи, без временных строк для флагов. [6/6 изолированных тестов и 159 000 сравнений](reports/wave120-desktop-tool-tooltip.md).
- [#0482 Каталог Codex](ready/0482-modules-codex-catalog-project-visibility.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: парсит обязательную строку видимости сразу в флаг. [1 204 сравнения и Rust-проверки](reports/wave120-codex-visibility.md); если уже наложен #0177, используйте [вариант для него](diagnostics/wave120-codex-visibility-after-0177.patch) **вместо** основного.
- [#0483 Стенд Terminal](ready/0483-desktop-terminal-trace-write-on-change.patch), Desktop на той же базе: не перезаписывает неизменный промежуточный trace.json. [8/8 тестов, 102 → 3 записи трассы](reports/wave120-terminal-trace.md); не ускорение приложения.
- [#0484 Дедупликация поиска для контекста](ready/0484-modules-context-pack-inline-search-bucket.patch), Modules на той же базе: хранит первый индекс без отдельного Vec, сохраняя точное сравнение при совпадении хешей. [43/43 и 48/48 на проверенном стеке, 600 сравнений](reports/wave120-context-search-bucket.md).


### Пачка #0485–#0490

- [#0485 Карточки источников](ready/0485-desktop-catalog-count-source-entries-directly.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: число записей берётся из собственного каталога вместо обхода всех элементов. [3 теста и 10 000 шагов](reports/wave121-desktop-catalog-source-count.md).
- [#0486 Бюджеты OpenCode Go](ready/0486-modules-open-code-go-borrow-budget-fields.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: четыре временных поля без отдельных строк для обычного JSON. [987 точных сравнений и проверка после #0450](reports/wave121-modules-go-borrow-budget-fields.md), #0450 не обязателен.
- [#0487 Проверка ELF в стенде SVG](ready/0487-desktop-svg-stand-stream-elf-digest.patch), Desktop на той же базе: считает SHA-256 без загрузки всего ELF в Python. [Восемь размеров и шесть отказов](reports/wave121-desktop-svg-stand-digest.md), измерен помощник, не GPU или Desktop.
- [#0488 Отпечатки резидентного хранилища](ready/0488-modules-compare-resident-fingerprint-without-string.patch), Modules на той же базе: два читателя сравнивают SHA-256 без временной строки. [153 теста на чистой базе и поверх проверенного стека #0479](reports/wave121-modules-resident-fingerprint.md), тот же самостоятельный патч.
- [#0489 Подсчёт ходов в eval](ready/0489-core-eval-count-validated-turns.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: счётчики вместо второго дерева после полной валидации журнала. [2/2 штатных теста, 289 сравнений и 6 отказов](reports/wave121-core-eval-turns.md).
- [#0490 Визуальные настройки SDK](ready/0490-extensions-sdk-move-visual-preferences-into-message.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: переносит готовую карту настроек в сообщение. [91/91 SDK и побайтное сравнение 240 кадров protocol-4 stdio](reports/wave121-extensions-sdk-visual-preferences.md).


### Пачка #0491–#0496

- [#0491 Геометрия скроллбара](ready/0491-desktop-scrollbar-reuse-resident-geometry.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: рост истории вне той же открытой страницы не перевыделяет буферы высот. [19 тестов, 4 096 сравнений](reports/wave122-desktop-scrollbar-geometry.md), также после #0399.
- [#0492 Изображения Responses](ready/0492-modules-openai-share-inline-image-builder.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: общий построитель локальных вложений и изображений из результатов инструментов, URL строится в одном буфере. [5/5 штатных тестов, 1 152 сравнения и проверенный стек](reports/wave122-modules-openai-inline-image.md).
- [#0493 Манифест для сравнения SVG](ready/0493-desktop-svg-stand-check-and-parse-same-manifest.patch), Desktop на той же базе: хеширует и разбирает одни байты. [15 целевых проверок и CLI-паритет на 34 синтетических записях](reports/wave122-desktop-svg-stand-manifest.md).
- [#0494 Подсветка превью Files](ready/0494-extensions-files-preview-match-language-extension.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: больше не разбирает строковый список до определения языка. [56/56 штатных и 4 064 одинаковых превью](reports/wave122-extensions-files-preview-language.md).
- [#0495 Выдача результатов инструментов](ready/0495-modules-display-tool-content-move-owned-payload.patch), Modules на той же базе: переносит компактные строки вместо временной копии в JSON. [1 620 сравнений и нативные stdio-проверки JSONL/SQLite](reports/wave122-modules-tool-content-reply.md).
- [#0496 Меню режимов поведения](ready/0496-core-render-behavior-menu-after-config-unlock.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: строит меню после освобождения блокировки конфигурации, без изменений правил. [11 штатных тестов, 150 A/B-сценариев, HTTP-проверка](reports/wave122-core-behavior-menu-config-unlock.md).


### Пачка #0497–#0502

- [#0497 Ключ полосы активности](ready/0497-desktop-activity-key-single-format.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: одно форматирование без промежуточного суффикса. [8/8 и 16 512 побайтно совпавших ключей](reports/wave123-desktop-activity-key.md), чистая база и #0405.
- [#0498 Элемент compaction Responses](ready/0498-modules-openai-check-compaction-item-before-clone.patch), Modules `34051698018278e1601defaf248d81fecbdf92c1`: проверяет элемент до копирования. [26/26 целевых и 299 одинаковых результатов и ошибок](reports/wave123-modules-openai-compaction-item.md); обычный успешный путь без прироста аллокаций.
- [#0499 Счётчик инструментов doctor](ready/0499-core-doctor-count-tools-without-specs.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: считает записи без запроса полных схем. [7/7 и побайтная сверка реальной команды](reports/wave123-core-doctor-tool-count.md), диагностика живых имён не меняется.
- [#0500 Короткий номер сессии](ready/0500-modules-share-canonical-short-session-parser.patch), Modules на той же базе: один канонический разбор вместо создания строки для сравнения. [153/153 и 11 501 сравнение](reports/wave123-modules-canonical-short-session-parser.md); правила, имена и ошибки прежние.
- [#0501 Источник Extensions на release-проверке](ready/0501-desktop-release-gate-pin-extension-source.patch), Desktop на той же базе: передаёт дочернему тесту уже проверенный checkout. [29 целевых проверок](reports/wave123-desktop-release-extension-pin.md); для стека #0321/#0322/#0324/#0365/#0449 использовать [вариант для него](diagnostics/wave123-release-extension-pin-over-stack.patch) **вместо** основного.
- [#0502 Отложенные HTTP-запросы SDK](ready/0502-extensions-sdk-iterate-deferred-query-pairs.patch), Extensions `9b9334bd89178befdd56abb57e3757fe5f511477`: перебирает уже имеющиеся пары без временного списка. [103/103 и 36 идентичных запросов к локальному стенду](reports/wave123-extensions-sdk-deferred-query.md).


### Пачка #0503–#0504

- [#0503 Язык подсветки diff](ready/0503-desktop-diff-borrow-highlight-language.patch), Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`: заимствует алиасы и уже нормализованные суффиксы. [32 270 синтетических сравнений и 1 650 путей исходников](reports/wave124-desktop-diff-highlight-language.md); только определение языка, не отрисовка.
- [#0504 Сборка текста ACP](ready/0504-core-acp-build-prompt-one-buffer.patch), Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`: объединяет текст и ссылки без временного списка строк. [9/9 нативных ACP-тестов и 9 331 A/B-сравнение](reports/wave124-core-acp-prompt-one-buffer.md). Одиночный текст и проверки допустимых типов по-прежнему обрабатываются по прежним правилам.


### Пачка #0505–#0510

Эта пачка подготовлена поверх новых `main`, где уже есть часть предыдущих правок Dot. Например, #0503 (подсветка diff) уже на новой базе Desktop, а #0504 (строка ACP) на новой базе Core. Перед переносом старых патчей сверяйте исходный код и не накладывайте уже вошедшие изменения повторно.

- [#0505 Ограничитель локальной сборки](ready/0505-desktop-limit-builds-to-available-cpus.patch), Desktop `e2613999c700290733060a9b447d72742e519c57`: считает доступные процессу CPU, а не все CPU машины. [43 проверки и реальная маска CPU Linux](reports/wave125-desktop-build-cpu-affinity.md), без замера скорости сборки.
- [#0506 Метаданные ошибки Responses](ready/0506-modules-skip-unused-responses-failure-metadata.patch), Modules `929e7befdc0fbd6c03d545734dab87fd56c7da21`: адаптер больше не копирует неиспользуемое JSON-поле. [4/4 теста и 1 899 одинаковых результатов](reports/wave125-modules-responses-failure-metadata.md).
- [#0507 Сверка префикса JSONL](ready/0507-modules-jsonl-compare-prefix-digests-without-hex.patch), Modules на той же базе: сравнивает SHA-256 без временной hex-строки, не отключая проверки. [154 штатных теста и отдельная файловая проверка](reports/wave125-modules-jsonl-prefix-digests.md).
- [#0508 Сохранение TOML-профиля](ready/0508-core-move-profile-toml-trees-on-save.patch), Core `afbc6f9443d2487b1e52d23d9ef2d70ae11b3a8a`: переносит готовые деревья вместо копирования. [55/55 нативных тестов и 64 совпавших документа](reports/wave125-core-profile-toml-transfer.md).
- [#0509 Категории каталога Desktop](ready/0509-desktop-index-catalog-category-chips.patch), Desktop на той же базе: индекс вместо повторных обходов, одиночная категория без лишних кнопок. [116 025 совпавших сценариев](reports/wave125-desktop-catalog-category-chips.md).
- [#0510 Переключатель Git-веток](ready/0510-extensions-git-build-branch-picker-from-cache.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: строит опции из имеющихся имён без промежуточной коллекции. [222 теста, 3 906 совпавших результатов](reports/wave125-extensions-git-branch-picker.md).


### Пачка #0511–#0515

- [#0511 Файлы конфигурации Portable](ready/0511-desktop-require-file-in-portable-configs.patch), Desktop `e2613999c700290733060a9b447d72742e519c57`: пустые вложенные папки больше не засчитываются за конфигурацию при обновлении. [55 проверок и точечный red/green](reports/wave126-desktop-portable-config-file.md), без полной сборки.
- [#0512 Поиск уже открытой сессии в SDK](ready/0512-extensions-sdk-borrow-existing-session-path.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: уже имеющийся ключ больше не копируется при обращении. [106 тестов и 829 совпавших ответов stdio на прогон](reports/wave126-extensions-sdk-borrowed-session.md).
- [#0513 Хвост журнала JSONL](ready/0513-modules-display-tail-reverse-delimiters.patch), Modules `929e7befdc0fbd6c03d545734dab87fd56c7da21`: блочный поиск границ строк, тот же порядок и те же срезы. [154 штатных теста с каждой стороны и 16 383 сравнения](reports/wave126-modules-display-tail-delimiters.md).
- [#0514 Текст истории Anthropic](ready/0514-modules-anthropic-move-owned-history-text.patch), Modules на той же базе: переносит строки обычных сообщений в JSON-запрос, не копируя. [18 штатных тестов с каждой стороны и 1 972 одинаковых результата](reports/wave126-modules-anthropic-owned-history.md).
- [#0515 Ранний выход из поиска по виджетам](ready/0515-desktop-stop-resolved-widget-queries.patch), Desktop на той же базе: для готовности или фокуса хватает первого совпадения; полное посещение доступно как раньше. [3 584 изолированных сравнения](reports/wave126-desktop-stop-widget-traversal.md), без GUI и полного crate.


### Пачка #0516–#0521

- [#0516 Буфер пути при поиске файлов](ready/0516-core-reuse-workspace-search-path-buffer.patch), Core `afbc6f9443d2487b1e52d23d9ef2d70ae11b3a8a`: переиспользует путь при проверке существования кандидатов. [По 15 штатных тестов до и после, 162 совпадения](reports/wave127-core-workspace-rank-path-buffer.md), кандидат из предыдущей пачки.
- [#0517 Вписывание графа](ready/0517-desktop-fit-graph-in-one-pass.patch), Desktop `e2613999c700290733060a9b447d72742e519c57`: границы вычисляются без временного вектора позиций. [3 прямых теста и 62 200 побитовых сравнений](reports/wave127-desktop-fit-graph-one-pass.md), не GUI/FPS.
- [#0518 JSON Cargo в UTF-8](ready/0518-desktop-decode-cargo-json-as-utf8.patch), Desktop на той же базе: обвязка больше не зависит от локали для стандартного вывода JSON. [54 проверки и два процесса с разными локалями](reports/wave127-desktop-cargo-json-utf8.md).
- [#0519 Разбор каталога OpenCode Go](ready/0519-modules-stream-open-code-go-catalog-projection.patch), Modules `929e7befdc0fbd6c03d545734dab87fd56c7da21`: строит итоговые списки по мере чтения, всё так же валидирует отбрасываемые строки. [149 сценариев по двум путям и пиковый расход разбора](reports/wave127-modules-go-catalog-stream-projection.md); несколько дополнительных запросов аллокатору при росте векторов.
- [#0520 Путь блоков общей истории JSONL](ready/0520-modules-reuse-shared-history-node-path.patch), Modules на той же базе: один буфер пути вместо нового на каждый блок. [154 штатных теста и A/B кодека](reports/wave127-modules-shared-history-node-path.md); проверки целостности сохранены.
- [#0521 Ссылочные определения Markdown](ready/0521-extensions-copy-literal-markdown-reference-prefix.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: копирует неизменяемое начало строки целиком, остальное экранирует как прежде. [68 нативных тестов и 720 совпавших деревьев](reports/wave127-extensions-markdown-reference-prefix.md).


### Пачка #0522–#0527

- [#0522 Проверка Extensions с флагами Cargo](ready/0522-desktop-preserve-extension-conformance-with-relative-jobs.patch), Desktop `c7d1e8f25cb938d6b2b8dcf01446498ead173aa5`: `--jobs=default` и знаковые числа не пропускают дополнительный тест. [34 теста и проверка выбора с настоящим Cargo](reports/wave128-desktop-cargo-jobs-conformance.md), без запуска полного обмена Extensions.
- [#0523 Последняя запись в кэше контекста](ready/0523-core-promote-hot-context-cache-entry.patch), Core `c9c2834229c548115a03c3abc55b3483a4ed6d70`: повторное чтение начинает с самой свежей записи; порядок LRU прежний. [5 штатных проверок и 16 384 совпавших состояния](reports/wave128-core-context-cache-hot-entry.md).
- [#0524 Навыки дополнений Desktop](ready/0524-desktop-stream-addon-skills.patch), Desktop на той же базе: считает и ищет по итератору, не собирая список ссылок. [4 681 вход и 46 812 совпавших решений статуса](reports/wave128-desktop-stream-addon-skills.md), без GUI.
- [#0525 Строки таблиц SDK](ready/0525-extensions-sdk-compact-table-strings.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: сокращает лишнюю ёмкость без безусловной копии; компактный результат прежний. [132 нативных теста и 270 совпавших JSON-значений](reports/wave128-extensions-sdk-table-strings.md).
- [#0526 Сверка заголовка RecordStore](ready/0526-modules-recordstore-read-seal-without-heap.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: читает заголовок JSONL в фиксированный буфер и сохраняет побайтную сверку. [5 нативных тестов](reports/wave128-modules-recordstore-seal.md).
- [#0527 Фаза сообщения с изображением](ready/0527-modules-preserve-assistant-phase-for-image-first.patch), Modules на той же базе: исходящий JSON сохраняет фазу, если изображение идёт первым. [162 запроса и 15/15 тестов изолированного кодировщика](reports/wave128-modules-responses-image-first-phase.md); часть вспомогательных типов из стенда, не полный новый Cargo и не запрос к провайдеру.


### Пачка #0528–#0533

- [#0528 Переразметка списка diff](ready/0528-desktop-remeasure-changed-diff-once.patch), Desktop `c7d1e8f25cb938d6b2b8dcf01446498ead173aa5`: при прежнем порядке файлов не сбрасывает высоты дважды. [17 тестов и 12 800 сравнений состояния](reports/wave129-desktop-remeasure-diff-once.md), без GUI.
- [#0529 Публикация отчёта Portable](ready/0529-desktop-publish-complete-release-smoke-report.patch), Desktop на той же базе: обычный файл заменяется только после записи полного JSON. [19 целевых тестов и 3 проверки режима](reports/wave129-desktop-release-smoke-atomic-report.md), не гарантия на случай отключения питания.
- [#0530 Файл и папка в дереве изменений Git](ready/0530-extensions-separate-git-file-and-directory-rows.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: при замене одного другим оба ряда видны и управляются отдельно. [82 теста, 3 072 обычных JSON-дерева без изменений](reports/wave129-extensions-git-file-dir-collision.md).
- [#0531 Изображения и подписи Pi](ready/0531-modules-pi-pair-images-with-projected-blocks.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: привязывает локальное изображение к созданному блоку, а не к индексу до фильтрации. [216 проверок Node с локальными картинками](reports/wave129-modules-pi-projected-image-blocks.md), без провайдера.
- [#0532 Статистика неотслеживаемых бинарников](ready/0532-core-stop-counting-untracked-binary-lines.patch), Core `c9c2834229c548115a03c3abc55b3483a4ed6d70`: останавливает чтение после обнаружения бинарных данных, полный размер всё так же учитывается в бюджете. [6 штатных и 147 519 сравнений потоков](reports/wave129-core-untracked-binary-lines.md).
- [#0533 Префикс кадра RecordStore](ready/0533-modules-read-canonical-record-frame-in-place.patch), Modules на той же базе: проверяет канонический заголовок без временной строки на кадр. [5 нативных проверок и побайтно прежний JSONL](reports/wave129-modules-recordstore-frame-prefix.md), отдельно и с #0526.


### Пачка #0534–#0539

- [#0534 JSON в результатах инструментов Pi](ready/0534-modules-pi-project-tool-json-as-text.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: проецирует структурированный JSON в текстовый блок вместо отказа следующего хода. [400 историй на локальном стенде](reports/wave130-modules-pi-tool-json.md), без провайдера.
- [#0535 Порядок строк при перетаскивании](ready/0535-desktop-reuse-reorder-layout-order.patch), Desktop `c7d1e8f25cb938d6b2b8dcf01446498ead173aa5`: неизменный порядок не копируется перед раскладкой. [16 тестов и 24 576 совпадений](reports/wave130-desktop-reuse-reorder-layout.md), без замера FPS.
- [#0536 Граница раскрытия цепочки Files](ready/0536-extensions-files-open-maximum-folded-chain.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: щелчок открывает последний каталог 33-уровневой свёрнутой цепочки. [60 тестов и 864 неизменных дерева для меньших глубин](reports/wave130-extensions-files-folded-depth.md), без запуска окна.
- [#0537 Лимиты архива настроек](ready/0537-desktop-align-settings-archive-size-budgets.patch), Desktop на той же базе: экспорт и восстановление считают размеры по одним правилам. [20 тестов, включая точный граничный размер](reports/wave130-desktop-settings-archive-budgets.md).
- [#0538 Превью запроса в анализе](ready/0538-core-move-compact-analysis-turn-previews.patch), Core `c9c2834229c548115a03c3abc55b3483a4ed6d70`: переносит короткий плотный буфер, если исходная запись отбрасывается. [3/3 нативных HTTP-теста и 902 совпавших сценария](reports/wave130-core-analysis-turn-previews.md).
- [#0539 Буфер выражения поиска в SQLite Memory](ready/0539-modules-fts-size-first-accepted-phrase.patch), Modules на той же базе: резервирует место под первую принятую фразу, не меняя выражение. [15 нативных проверок и 2 197 совпадений](reports/wave130-modules-memory-fts-first-phrase.md); два альтернативных подхода не прошли критерий пользы.


### Пачка #0540–#0545

- [#0540 Конфликт ключей при восстановлении настроек](ready/0540-desktop-reject-colliding-relocated-settings-bindings.patch), Desktop `c7d1e8f25cb938d6b2b8dcf01446498ead173aa5`: перестаёт молча перезаписывать привязку, если два пути превращаются в один. [20 штатных проверок и 21 в серии с #0537](reports/wave131-desktop-relocated-settings-bindings.md).
- [#0541 Обрыв потока OpenCode после начала ответа](ready/0541-modules-opencode-mark-started-after-projected-output.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: наличие уже сформированной дельты исключает неверную классификацию как обрыва до старта. [84 локальные проверки Node](reports/wave131-modules-opencode-started-output.md), без провайдера.
- [#0542 Таблица сверки каталога сессий](ready/0542-modules-catalog-pack-last-observations.patch), Modules на той же базе: байты последнего наблюдения хранятся отдельно, без промежутков выравнивания. [5 нативных тестов и 46 656 трасс](reports/wave131-modules-catalog-packed-observations.md); две аллокации вместо одной, меньший буфер.
- [#0543 UUID при поиске дочерней карточки](ready/0543-core-stack-uuid-for-child-card-lookup.patch), Core `c843285f2ecb83f71fc816ba6f5fc04bb5cfca85`: временная строка больше не выделяется на каждый показ вызова. [23 штатных теста и 720 совпавших карточек](reports/wave131-core-child-card-uuid.md), без выполнения инструментов.
- [#0544 Удаление вложения из черновика](ready/0544-desktop-remove-draft-attachment-by-occurrence.patch), Desktop на той же базе: запоздалый клик действует на выбранное вложение, а не на старый номер строки. [6 проверок Rust и 708 последовательностей кликов](reports/wave131-desktop-draft-attachment-occurrence.md), без реального окна.
- [#0545 Подпись почти полного лимита](ready/0545-extensions-quota-show-almost-full-label.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: отличает уже начатый расход от ровно 100% остатка. [16 модульных и 9 процессных тестов, локальный stdio/HTTP](reports/wave131-extensions-quota-nearly-full-label.md). Расчёт не меняется.


### Пачка #0546–#0551

- [#0546 Индекс выбранных тегов](ready/0546-desktop-index-selected-tag-suggestions.patch), Desktop `3cd3cb2e39b05fed7e12383100a6fc207d1c2c9d`: подсказки не перечитывают весь набор выбранных тегов для каждого кандидата. [4 нативные проверки и 27 000 совпадений](reports/wave132-desktop-tag-suggestions-index.md).
- [#0547 Разделители текста в потоке Pi](ready/0547-modules-pi-separate-visible-stream-parts.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: видимые части не склеиваются, результат совпадает с сохранённым текстом. [1 000 потоков и 20 нестриминговых контролей](reports/wave132-modules-pi-visible-stream-parts.md); не запрос к реальной модели.
- [#0548 Ключ кэша сохранённого плана](ready/0548-extensions-plan-key-only-effective-arguments.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: не перечитывает план при изменении замещённых аргументов. [29 тестов и 38 совпавших кадров локального процесса](reports/wave132-extensions-plan-effective-arguments.md).
- [#0549 Git-версия распакованного Desktop](ready/0549-desktop-dont-stamp-untracked-source-with-parent-commit.patch), Desktop на той же базе: не выдаёт коммит чужого родителя за версию исходников. [7 проверок Cargo и Git на мини-крейте](reports/wave132-desktop-build-source-metadata.md).
- [#0550 Ошибка slash-команды](ready/0550-core-borrow-slash-command-error-output.patch), Core `c843285f2ecb83f71fc816ba6f5fc04bb5cfca85`: заимствует выход до форматирования ошибки, не делая лишнюю копию. [840 A/B и штатная нативная HTTP-проверка](reports/wave132-core-slash-command-error-output.md); исполнение команд не меняется.
- [#0551 Обычные метки фактов JSONL](ready/0551-modules-jsonl-write-plain-memory-tags-once.patch), Modules на той же базе: пропускает повторный разбор уже типизированной записи с простыми метками. [9 нативных проверок с каждой стороны и 511 сравнений файлов/ошибок](reports/wave132-modules-jsonl-memory-plain-tags.md); сложные случаи остаются на прежнем пути.


### Пачка #0552–#0557

- [#0552 Глубина вложенной карточки](ready/0552-desktop-pass-visible-depth-to-tool-row.patch), Desktop `3cd3cb2e39b05fed7e12383100a6fc207d1c2c9d`: проверка видимости и отступ используют один обход родителей вместо двух. [3 изолированных теста Rust и 54 648 сравнений; без GUI](reports/wave133-desktop-tool-row-depth.md).
- [#0553 Независимое демо «Файлов»](ready/0553-extensions-isolate-files-settings-preview.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: превью не читает живое дерево проекта и не меняет его выделение. [59 штатных тестов и новый процессный тест SDK; 129 → 5 строк на стенде](reports/wave133-extensions-files-settings-preview.md).
- [#0554 Явный выбор инструмента Responses](ready/0554-modules-honor-named-tool-on-empty-responses-list.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: пустой список больше не подменяет обязательное имя режимом auto. [18 изолированных тестов Rust и 288 A/B-сценариев; без провайдера](reports/wave133-modules-responses-named-tool-empty.md).
- [#0555 Кэш архивов Ghostty](ready/0555-desktop-key-ghostty-archives-by-source-pin.patch), Desktop `3cd3cb2e39b05fed7e12383100a6fc207d1c2c9d`: смена версии или зеркала больше не подхватывает старый архив того же пакета. [21 Python-тест; без полной Zig-сборки](reports/wave133-desktop-ghostty-archive-pin.md).
- [#0556 Граница превью сессии](ready/0556-core-bound-session-preview-trimming.patch), Core `c843285f2ecb83f71fc816ba6f5fc04bb5cfca85`: не перечитывает пробельный хвост, когда 161-й видимый символ уже требует многоточия. [9 нативных тестов с каждой стороны и 11 050 сравнений Unicode](reports/wave133-core-session-preview-tail.md).
- [#0557 Владение строкой поиска памяти](ready/0557-modules-move-recall-query-into-store-request.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: передаёт уже разобранный запрос в хранилище без копии. [3 нативных изолированных проверки на вариант, 69 входов, JSONL и SQLite FTS5](reports/wave133-modules-recall-query-ownership.md).

[Сверка предыдущих 47 патчей](reports/wave133-apply-preflight-547.md): 44 накладываются на проверенные main, трём Modules нужен перенос на текущую базу. Это проверка наложения, не сборка.

### Пачка #0558–#0563

- [#0558 Одна проверка при склейке потоковых событий](ready/0558-desktop-validate-stream-append-once.patch), Desktop `3cd3cb2e39b05fed7e12383100a6fc207d1c2c9d`: проверяет совместимость пары только один раз, не поглощая разделители. [4 изолированных Rust-теста, 16 116 коротких и 2 550 граничных сравнений](reports/wave134-desktop-stream-append-once.md).
- [#0559 Описание модели OpenCode](ready/0559-modules-opencode-describe-without-execution-settings.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: не собирает исполнительные настройки ради списка возможностей. [3 штатных Node-теста и 150 сравнений; SDK стенда, без сети](reports/wave134-modules-opencode-describe-settings.md).
- [#0560 Версии зависимостей vendor-тестов](ready/0560-desktop-refresh-vendor-tests-from-client-lock.patch), Desktop `3cd3cb2e39b05fed7e12383100a6fc207d1c2c9d`: подхватывает изменения Cargo.lock приложения, сохраняя тестовый граф на обычном повторном запуске. [7 тестов, обновление и откат с настоящим Cargo офлайн](reports/wave134-desktop-vendor-test-lock.md).
- [#0561 Жизненный цикл отчёта Usage](ready/0561-extensions-release-idle-usage-snapshot.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: последний закрытый отчёт освобождает снимок и останавливает таймер; открытые отчёты обновляются. [11 нативных тестов и отдельная проверка stdio/HTTP](reports/wave134-extensions-idle-usage-snapshot.md).
- [#0562 Чтение плана Core](ready/0562-core-borrow-published-inspect-plan.patch), Core `c843285f2ecb83f71fc816ba6f5fc04bb5cfca85`: сериализует опубликованный план без полного клона и вне блокировки. [2 HTTP-теста до и после и 72 изолированных случая; байты ответа совпали](reports/wave134-core-inspect-plan-borrow.md).
- [#0563 Отмена поиска кандидатов сессий](ready/0563-modules-cancel-cold-candidate-discovery.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: передаёт отмену воркера в обход каталога и не выдаёт частичный список как успех. [3 нативных изолированных теста с каждой стороны, JSONL и SQLite; без RPC](reports/wave134-modules-cancel-cold-candidates.md).

[Сверка всех 553 предыдущих патчей](reports/wave134-apply-all-553.md): 50 накладываются вперёд, 357 только обратно, 146 требуют разбора. Наложение проверено без сборки.

### Пачка #0564–#0569

- [#0564 Маршруты вкладок Git](ready/0564-extensions-borrow-git-view-route-arguments.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: определяет тип вкладки по заимствованному пути или хэшу, без копии. [81 штатный тест до и после, 8 524 сравнения и локальный protocol 4](reports/wave135-extensions-git-view-route-arguments.md).
- [#0565 Уникальные провайдеры при загрузке конфига](ready/0565-core-borrow-provider-preload-keys.patch), Core `c843285f2ecb83f71fc816ba6f5fc04bb5cfca85`: собирает список по ссылкам в существующей фоновой задаче, без копии каждого имени. [7 штатных тестов до и после, включая HTTP, и 27 342 сравнения порядка](reports/wave135-core-provider-preload-keys.md).
- [#0566 Одновременная чистка кэша истории](ready/0566-modules-count-peer-evictions-in-cache-quota.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: учитывает место, уже освобождённое соседним процессом, не удаляя следующую страницу зря. [3 проверки извлечённых функций и 6 на временных файлах; без полного Cargo](reports/wave135-modules-peer-cache-evictions.md).
- [#0567 Один хеш ELF при обновлении модулей](ready/0567-desktop-reuse-module-elf-digest-in-release.patch), Desktop `3cd3cb2e39b05fed7e12383100a6fc207d1c2c9d`: два манифеста берут один свежий SHA после разделения символов. [63 штатных проверки и 64 поверх #0511; настоящие cc, readelf и objcopy](reports/wave135-desktop-module-release-digests.md).
- [#0568 Холодный поиск модели OpenCode Go](ready/0568-modules-use-published-go-catalog-result.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: берёт результат из того же снимка, который опубликовал запрос, не перечитывая уже заменённый каталог. [80 последовательных случаев, два конкурентных порядка и 5 изолированных тестов, без сети](reports/wave135-modules-go-catalog-publication.md).
- [#0569 Границы кэша высот истории](ready/0569-desktop-merge-disclosure-height-exclusions.patch), Desktop `3cd3cb2e39b05fed7e12383100a6fc207d1c2c9d`: раскрытая карточка учитывает затронутые строки и выше себя. [71 нативный тест и 111 111 сравнений без окна](reports/wave135-desktop-disclosure-height-ranges.md).

### Пачка #0570–#0575

- [#0570 Проверка изображений перед запросом к модели](ready/0570-core-skip-image-scan-for-capable-models.patch), Core `c843285f2ecb83f71fc816ba6f5fc04bb5cfca85`: пропускает обход истории у моделей, которые принимают изображения, сохраняя прежний отказ для текстовых. [7 штатных тестов с каждой стороны и 5 120 результатов и ошибок](reports/wave136-core-shaper-image-capability.md).
- [#0571 Строгий аудит каталога сессий](ready/0571-modules-report-directory-metadata-errors-in-catalog-audit.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: сообщает об ошибках чтения метаданных папки вместо ложного успеха, обычный список не меняется. [5 изолированных тестов Rust с реальными временными каталогами; совместим с #0563 в обоих порядках](reports/wave136-modules-catalog-audit-directory-metadata.md).
- [#0572 Роль сообщения Anthropic](ready/0572-modules-skip-known-anthropic-user-role-scan.patch), Modules `53810e71c11a64b05e43e065ffb053905490014e`: у User и Developer роль известна без отдельного обхода частей сообщения. [18 изолированных штатных тестов и 3 700 побайтных сравнений, без провайдера](reports/wave136-modules-anthropic-known-role.md).
- [#0573 Последняя страница Git-графа](ready/0573-extensions-stop-git-graph-after-last-page.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: запоздавший клик не загружает несуществующую следующую страницу, обычное обновление работает. [82 штатных теста и локальный процесс протокола 4](reports/wave136-extensions-git-graph-last-page.md).
- [#0574 Отчёт о размере сборки Forge](ready/0574-desktop-measure-published-forge-artifact.patch), Desktop `3cd3cb2e39b05fed7e12383100a6fc207d1c2c9d`: обмеряет каталог фактически опубликованной сборки, а не старую обычную поставку. [139 штатных тестов и 2 отдельных прогона процесса Portable с фиктивной сборкой](reports/wave136-desktop-forge-build-report.md).
- [#0575 Захват полосы прокрутки истории](ready/0575-desktop-release-drag-on-empty-history.patch), Desktop `3cd3cb2e39b05fed7e12383100a6fc207d1c2c9d`: при исчезновении истории сбрасывает захват и в GPUI, не мешая обычной догрузке. [3 изолированных теста с нативным ListState и 19 531 последовательность, без окна](reports/wave136-desktop-history-release-drag.md).

### Пачка #0576–#0581

- [#0576 Повтор записи метаданных](ready/0576-modules-release-metadata-ledger-before-receipt-hydration.patch), Modules `da2899f32b4f15811c509d261d78d6f4717ea643`: освобождает входной JSON и реестр операций до загрузки сохранённого результата, формат записей прежний. [5 изолированных Rust-тестов на реальных временных файлах; снижение пика только в указанном сценарии](reports/wave137-modules-metadata-receipt-memory.md).
- [#0577 Подтверждённые события потока Pi](ready/0577-modules-pi-count-accepted-stream-events.patch), Modules `da2899f32b4f15811c509d261d78d6f4717ea643`: счётчик включает только события, подтверждённые host callback. [764 локальных сценария; для стека с #0547 используйте [вариант для серии](diagnostics/wave137-pi-events-after-0547.patch), не оба](reports/wave137-modules-pi-accepted-stream-events.md).
- [#0578 Неполное штатное расширение в Portable](ready/0578-desktop-reject-incomplete-bundled-extension-directories.patch), Desktop `14b8c88787dfa804b3173440926ede92b866e7eb`: не публикует сборку с видимой папкой штатного расширения без манифеста; обновление расширений может чинить базу. [141 тест и 142 поверх #0511; правила ID и доверия прежние](reports/wave137-desktop-incomplete-bundled-extension.md).
- [#0579 Явное обновление Git](ready/0579-extensions-refresh-git-without-stale-transport-cache.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: не возвращает старый ответ или ошибку из секундного кэша, обычная перерисовка не добавляет запросов. [81 тест, 82 в стеке и отдельный локальный процесс](reports/wave137-extensions-git-explicit-refresh.md).
- [#0580 Загрузка страницы при переходе в истории](ready/0580-desktop-stop-refetching-same-seek-page.patch), Desktop `14b8c88787dfa804b3173440926ede92b866e7eb`: при неполном ответе повторяет запрос только на изменившейся границе. [97 изолированных Rust-тестов и 360 сценариев, без окна](reports/wave137-desktop-seek-identical-history-page.md).
- [#0581 Владение сессией во время запроса статистики](ready/0581-core-release-live-owner-before-session-usage-read.patch), Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`: чтение ждёт только с выбранным хранилищем, не удерживает закрытый AppServer. [два нативных прогона трёх HTTP-адресов и два соседних теста; журнал без изменений](reports/wave137-core-session-usage-owner.md).

### Пачка #0582–#0587

- [#0582 Источник hook SDK в замере сборки Modules](ready/0582-desktop-record-hook-sdk-source-in-module-bench.patch), Desktop `14b8c88787dfa804b3173440926ede92b866e7eb`: записывает коммит Core, из которого взят SDK, не добавляя Core в сборку. [47 связанных тестов и два локальных Git-коммита с разным SDK](reports/wave138-desktop-modules-build-sdk-source.md).
- [#0583 Превью многострочного поля](ready/0583-desktop-use-editor-rope-preview-metrics.patch), Desktop `14b8c88787dfa804b3173440926ede92b866e7eb`: берёт готовые метрики Rope и не строит строку, если превью не показывается. [12 изолированных Rust-тестов и 6 144 совпавших сравнений без окна](reports/wave138-desktop-editor-rope-preview.md).
- [#0584 Поиск ссылок Markdown при CRLF](ready/0584-extensions-limit-crlf-markdown-autolink-scan.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: ограничивает распознавание ссылок областью вокруг URL вместо всего документа. [68 тестов, 2 646 сравнений диапазонов и 126 одинаковых ответов процесса](reports/wave138-extensions-markdown-crlf-link-scan.md).
- [#0585 Путь к файлу вложения](ready/0585-modules-build-attachment-object-path-once.patch), Modules `da2899f32b4f15811c509d261d78d6f4717ea643`: строит путь в одном буфере без повторов; проверки и операции с файлом прежние. [4 изолированных Rust-теста и 6 720 совпадений, чтение на временных файлах](reports/wave138-modules-attachment-path-buffer.md).
- [#0586 Восстановление ответа Responses из потока](ready/0586-modules-stream-reconstructed-responses-items.patch), Modules `da2899f32b4f15811c509d261d78d6f4717ea643`: обрабатывает недостающие записи по одной, сохраняя буферы для повторного восстановления. [19 изолированных Rust-тестов и 288 сравнений двух завершений, без сети](reports/wave138-modules-responses-lazy-reconstructed-items.md).
- [#0587 Один ключ каталога при показе списка моделей](ready/0587-core-lookup-display-catalog-key-once.patch), Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`: не пересчитывает составной ключ при промахе или устаревшей записи; выбор модели и discovery прежние. [25 штатных тестов и 9 случаев со счётчиком; совместим с #0565](reports/wave138-core-display-catalog-key-once.md).

[Связка #0569 → #0580](reports/wave138-desktop-seek-disclosure-stack.md): после #0569 используйте вариант #0580 для серии вместо основного. 98 изолированных тестов, не полная сборка.

### Пачка #0588–#0593

- [#0588 UUID при открытии сессии только для чтения](ready/0588-modules-skip-unused-generation-on-readonly-session-open.patch), Modules `da2899f32b4f15811c509d261d78d6f4717ea643`: не генерирует UUID, который не записывается; создание поколения для записи оставлено. [5 изолированных Rust-тестов на двух бекендах, 64 сессии на стенде](reports/wave139-modules-readonly-session-generation.md).
- [#0589 Обрыв служебного блока Anthropic](ready/0589-modules-hide-incomplete-anthropic-dsml-suffix.patch), Modules `da2899f32b4f15811c509d261d78d6f4717ea643`: скрывает незавершённый служебный хвост и сохраняет обычные символы вне блока. [30 изолированных Rust-тестов и 12 292 сравнения без провайдера](reports/wave139-modules-anthropic-dsml-suffix.md).
- [#0590 Подсчёт размеров Portable](ready/0590-desktop-inventory-portable-with-one-stat.patch), Desktop `14b8c88787dfa804b3173440926ede92b866e7eb`: один запрос метаданных на файл вместо трёх; итоговый состав и ссылки прежние. [3 штатных теста, 5 вместе с #0574 и #0582, 4 096 файлов на стенде](reports/wave139-desktop-portable-inventory-one-stat.md).
- [#0591 Кнопка «Назад» у компактного списка расширения](ready/0591-desktop-show-back-only-picker-header.patch), Desktop `14b8c88787dfa804b3173440926ede92b866e7eb`: отображается без заголовка и поля поиска, отправляет прежнее действие. [5 изолированных тестов GPUI, включая один callback от клика, без системного окна](reports/wave139-desktop-back-only-picker.md).
- [#0592 Опрос Quota на статической странице настроек](ready/0592-extensions-stop-quota-tick-on-static-settings.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: незавершённый запрос не запускает повторные кадры после закрытия последнего попапа, живые отчёты обновляются. [16 модульных и 10 процессных тестов; 13 → 0 кадров при одном и том же GET](reports/wave139-extensions-quota-settings-idle.md).
- [#0593 Обход файлов рабочего каталога вне Git](ready/0593-core-reuse-filename-in-nongit-workspace-walk.patch), Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`: использует уже полученное имя вместо его копии, сохраняет порядок и границу обхода. [9 штатных тестов и 6 сравнений на реальных временных деревьях, включая 50 001 файл](reports/wave139-core-nongit-workspace-filename.md).

### Пачка #0594–#0599

- [#0594 Проверка пустого поля ввода](ready/0594-desktop-check-input-emptiness-without-copying-text.patch), Desktop `14b8c88787dfa804b3173440926ede92b866e7eb`: проверяет состояние редактора без сборки копии всего текста. [2 изолированных теста GPUI и 36 сочетаний фокуса и текста; без системного окна](reports/wave140-desktop-input-emptiness.md).
- [#0595 Таймер TPS без живых виджетов](ready/0595-extensions-stop-tps-ticks-without-live-views.patch), Extensions `ae71d632df28529516de7e886ac72f80bac494a1`: не перерисовывает статические настройки после закрытия живого виджета, не ломает соседний отчёт. [10 нативных и 3 процессных теста, 16 → 0 повторных кадров в локальном сценарии](reports/wave140-extensions-tps-settings-ticks.md).
- [#0596 Отменённое чтение каталога OpenCode](ready/0596-modules-skip-validation-work-for-cancelled-catalog-read.patch), Modules `da2899f32b4f15811c509d261d78d6f4717ea643`: не проверяет результат, который никто уже не ждёт и который не попадёт в кэш; живые запросы проверяются полностью. [90 расписаний и 6 тестов Node, включая стек с #0559; без сети](reports/wave140-modules-opencode-abandoned-catalog.md).
- [#0597 Обязательный протокольный тест расширений](ready/0597-desktop-keep-extension-protocol-test-with-cargo-output-flags.patch), Desktop `14b8c88787dfa804b3173440926ede92b866e7eb`: не пропускается из-за параметров каталога, профиля и формата вывода Cargo. [79 штатных тестов и 10 режимов с настоящим Cargo офлайн](reports/wave140-desktop-extension-test-cargo-flags.md).
- [#0598 Повторный поиск снимка истории](ready/0598-modules-reuse-checked-snapshot-on-read-fallback.patch), Modules `da2899f32b4f15811c509d261d78d6f4717ea643`: резервное чтение использует тот же уже проверенный снимок, все проверки входа сохранены. [43 008 совпавших маршрутов и ошибок; изолированный Rust, не полный backend](reports/wave140-modules-checked-snapshot-fallback.md).
- [#0599 Ключ сессии для события активности](ready/0599-core-reuse-session-key-for-activity-event.patch), Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`: событие использует тот же путь, по которому нашли сессию; правила допуска прежние. [8 штатных тестов и точные SSE-байты на обычных путях](reports/wave140-core-session-activity-key.md).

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
