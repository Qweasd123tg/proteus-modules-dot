# Первые кандидаты: Core и Modules

- `core-background-tool-preview.patch`: на Core `e3fe3ca4e91f1ab5b2805f1fb9e7707331b9465c`. Применяет существующий ограниченный JSON-предпросмотр к effective_args фоновых карточек. Основной агент, фактический вызов и долговечный журнал не меняются. Тест в патче проверяет отсутствующее значение, короткое, явный null, большое UTF-8 с экранированием и сохранение предпросмотра после завершения инструмента. Это не исправляет отдельный путь живых событий Desktop.
- `modules-stream-working-index.patch`: на Modules `8485bf461f5a489d8b9291f62b01546534b86bf3`. Те же JSONL-строки идут через BufWriter во временный файл; flush предшествует атомарной замене. Исчезает полный промежуточный буфер. Повторная сериализация индекса и набор блоков не меняются.

Оба патча проверены `git diff --check` и прямым/обратным `git apply` на точных входных файлах. Rust toolchain на текущем стенде не установлен; сборка, нативные проверки, PSS и интеграция не выполнены, в счётчик патчей не включены.

Следующая проверка: `cargo test -p proteus-core --lib app_server::turn_progress::tests`; для Modules — тест `a_large_index_stays_on_disk_and_only_counters_and_notes_reach_the_request`, сравнение JSONL, контроль отказа записи и пика воркера. [Общий аудит](../../workstreams/stability/COMPONENT-MEMORY-AUDIT.md).
