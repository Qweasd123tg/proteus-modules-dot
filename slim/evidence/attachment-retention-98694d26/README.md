# Storage: старый процесс и Conversation после сжатия истории

Штатный тест Core `images::attachment_retention_negotiates_old_and_conversation_processes` прошёл: **1 passed, 0 failed, 18 filtered out**. Это один нативный интеграционный тест с четырьмя сценариями, не новый патч.

| Хранилище | Чат создан старым процессом, проверен новым, вновь открыт старым | Чат создан сразу в Conversation |
|---|---|---|
| JSONL | пройдено | пройдено |
| SQLite | пройдено | пройдено |

Старый процесс не поддерживает проверку удержания вложений и даёт `RetainAll(Unsupported)`. Новый процесс на том же чате возвращает владельца `Session`; на новом формате — `Conversation`. В каждом случае проверены один PNG (40 513 байт), SHA-256 объекта и полный список причин сохранения: история, запрос модели, след хука и квитанция загрузки. Сжатие убрало изображение из рабочего контекста, но исходное сообщение и байты доступны при холодном открытии. После повтора загрузки совпали рабочая история, содержимое PNG и MIME. Между снимком журнала сразу после инспекции и снимком после возобновления совпали сессия, ревизия и хеш содержимого. Это не побайтовое сравнение всех файлов до и после инспекции.

Пять вызовов локальной тестовой модели в каждом сценарии сверены с журналом: порядок, идентификаторы хода и обмена, сообщения, числа изображений `[1, 1, 1, 1, 0]`. Настоящий API модели, GUI, очистка вложений и все остальные тесты в этот прогон не входили.

## Состав

- Dot `91912ff36fd09eedb68d511bfc6a9385605697fa`. Modules `98694d265acb8fba1d9aae6200d79ee579c802d7`, 15 Storage-патчей 0006, 0008, 0012, 0019, 0025, 0029, 0035, 0044, 0050, 0066, 0072, 0079, 0085, 0092, 0104, затем `slim/fixups/jsonl-empty-chat-recency.patch`. Без устаревшего 0095 и опциональных правок. Сохраняется предупреждение о неиспользуемом импорте Uuid после 0050.
- SDK и Core `ccaec5b94d8e0e6a827024f5962f368a079e9a5b`. SDK чистый; библиотека Core с 0103 (только три файла текстового представления топологии; SHA-256 diff `78884ea35a3abff6c0d5f8453fd124b0e4b1d1f6c58c234f86cb9ebafec5a038`). Источники самого теста и его фикстур совпали с исходным коммитом. Прошлый worker и reference: Modules `b8f6191a004db2362daf55e840bc3f1b96382952`, SDK `0aadcacdc81b05a21e12ae604ea06f9e8f7a1f8d`.
- Полный workspace Modules в офлайн-режиме не разрешил зависимость htmd из web-fetch. В изолированной сборке оставлены только `components/session-storage-module`, `storage/record-store` и `storage/session-storage`. Все файлы этих трёх пакетов совпали с подготовленной версией. Все 184 записи отфильтрованного lock совпали с исходным lock из 447 записей по имени, версии, источнику и контрольной сумме. Rust 1.95.0, `cargo build -j1 --offline --locked -p proteus-session-storage-module --bin proteus-session-storage-module --all-features`. Это не полная пересборка workspace.
- Тест: Rust 1.100.1, `rustc --test` штатного `crates/proteus-core/tests/execution_boundary.rs`, с готовыми библиотеками Core по точным Cargo fingerprints. Переменные `PROTEUS_TEST_REFERENCE_MODULE`, `PROTEUS_TEST_LEGACY_SESSION_STORAGE_MODULE`, `PROTEUS_TEST_SESSION_STORAGE_MODULE` указывали на три раздельных исполняемых файла. Запуск: `execution_boundary --ignored --exact images::attachment_retention_negotiates_old_and_conversation_processes --test-threads=1 --nocapture`.

SHA-256 исполняемых файлов до и после теста:

| Файл | SHA-256 |
|---|---|
| Прошлый worker | `229f3bc2bac91e3469da8d2549e1e9acae0befa22cb43e9de41286491980b51e` |
| Reference | `127cda9e2f5c5fdfd94b48b0aaa71b04db89ab9995adac799e5dfe69a22937df` |
| Новый worker | `5bce7247d1d71339e6ae52d9c820f2ff5af184bdac0999a243c0ea38ca0fcead` |
| execution_boundary | `d5bb540e2e5980433f85f55064f6a2bb08328d5efd71e38ea3475065e16d7476` |
