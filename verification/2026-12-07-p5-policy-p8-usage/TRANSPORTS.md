# Сквозная проверка P5 / PR-12 и P8 / PR-17

Нативный Core CLI построен на точном дереве `fb3349dd538860ecb98737772ec81cb391f794a1`, база `5e41a387e676c2bdc5b0b2e457bc8c4e504ae33b`. Rust 1.95, Cargo `--locked --offline --jobs 1`, без incremental, debug=0. CLI SHA-256 `4b7df9101246a3fae8a8d837a7a8c81bac907186f780da826c2cd1912c358bf9`, 95 459 128 байт.

- `hook_runtime independently_useful_process_hooks_change_actual_request_and_tool_result`: 1/1 после изменения матрицы полномочий. [Внешний наблюдатель](../../p5-extensions/pr12-explicit-authority/native-observer-result.txt) также повторно прошёл с отключённой и включённой подпиской на существующую точку.
- [Проверка команды UsageSummary](../../p8-application/pr17-borrowed-usage/verify_usage_transports.py): одна синтетическая сессия с одним записанным запросом модели. После открытия через stdio и через локальный HTTP весь ответ совпал как JSON, байты журнала не изменились. Ветка отчёта во время публикации отличается от этого прогона: её отдельно изолировали в [serde-сценариях](../../p8-application/pr17-borrowed-usage/standalone-results.txt).

Воспроизведение parity: `python3 -B verify_usage_transports.py /path/to/Core /path/to/proteus /path/to/reference-worker /path/to/storage-worker`. Только временный профиль, фиктивная модель и loopback. Те же worker SHA, что в [предыдущем интеграционном прогоне](../2026-12-07-p5-p8-native-integration/README.md). Нет Desktop, живого профиля, сетевого провайдера или проверки полного выпуска.
