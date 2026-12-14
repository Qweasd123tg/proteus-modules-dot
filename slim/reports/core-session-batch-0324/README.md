# Шесть патчей сессий Core вместе

База Core `67be9d73c1344135ec857bf2859345179a103679`, тестовый reference-модуль построен из Modules `62165750859f43c98e03f29c62f084814589ee6b` с контрактами SDK из его lockfile. Порядок: **#0295 → #0301 → #0307 → #0313 → #0318 → #0324**. До и после отдельно собран тестовый бинарник `proteus-core --lib` на Rust 1.100.1. Откат вернул все десять затронутых файлов к байтам базы.

Отбор: transcript, analysis, latest usage и query, события AppServer, прогресс хода и удалённое хранилище сессии. Подключён реально собранный штатный `proteus-reference-module` для синтетических моделей и журналов и использованы обычные тестовые реализации там, где они входят в существующий тест. Без явной привязки этого модуля исходный пробный запуск не был полноценным: пяти тестам не хватало fixture; результат ниже относится к обоим прогонам с привязкой.

**166/166 тестов на каждой стороне**, 0 игнорировано, 804 вне фильтра. Совпали сортированные имена и исходы (SHA-256 `b1e6174d94686e876cb68cb573ab7fdfe3278ca8c528e8b42e0ce0396b0bc`). Проверены, среди прочего, холодное чтение диагностики, активное продолжение хода, повторное открытие, возобновление и отображение снимка. Это не полный Core/HTTP/бенчмарк Desktop или реальные данные пользователя. Патч к счётчику не добавлен.

Для воспроизведения: построить `cargo build --locked -p proteus-reference-module --bin proteus-reference-module` на указанной базе Modules и передать путь в `PROTEUS_TEST_REFERENCE_MODULE`. На обеих версиях Core выполнить `cargo test --locked -p proteus-core --lib -- app_server::transcript:: app_server::http::analysis:: app_server::http::sessions::latest_usage_tests:: app_server::http::query:: app_server::events:: app_server::turn_progress:: core::session_store::remote:: --test-threads=1`.
