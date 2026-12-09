# Core: ворота штатной проверки отложенного каталога

Точный Dot `60e43121d36cb965ec5eceace2d694eaf377b0c9`, `coupling/candidates/core-defer-discardable-active-catalog-fallback.patch`: raw Git blob `bec55e05aed121de855dbf84d97c80a86eaa04e3`, 2696 Б, SHA-256 `89056762e1ea63558a4a5efecb6e2850be0694545eeae8cb6a41e45119f3172f`. Побайтно совпал с авторским. На временном индексе фактические forward/reverse: Core+29 `0253a0e0c58ff4ddd42e2d9011b74e8523ebc057` → `27701414428527ea5996d2b1f8a8b3d06cf954d6` → прежнее дерево. Рабочие source/index/объект ELF `e06d9e8a6d0da47a7a33d5c615ec1a4f6bc427fc05642ec59e65f3c5c7ee792d` оставлены на проверенном +29.

## Прямые штатные сценарии для следующей доступной сборки

- `app_server::model_selection::tests::configured_projection_preserves_alias_order_route_identity_and_live_model`: сам изменённый `local_model_options`, порядок, живой выбор и byte parity local против fallback.
- `app_server::http::tests::config_loading::local_config_remains_available_while_external_catalog_is_loading`: холодный Local использует настроенный вариант и не запускает каталог; обычный HTTP обработчик после выпуска блокировки видит каталог. Fixture `process_model.py` локально отвечает на describe/catalog с временными файлами, не запускает генерацию.
- `app_server::http::tests::config_loading::model_setting_can_acknowledge_before_the_inactive_catalog`: Active, затем тёплый Cached через подтверждение обычной настройки в другом чате (`catalog_pending=false` и отсутствие повторной записи маркера), выбор сразу с известными reasoning-вариантами, без запроса стороннего провайдера.

Эти сценарии подтверждают внешний результат, а не количество построений скрытого fallback. У автора есть отдельный диагностический diff только для теста SHA-256 `3724aae66f670a3323b1d034fbc237baa3da8817de150591b8ff880dbe362fbf`: на точном существующем HTTP fixture сбрасывает счётчик перед cold/warm GET, требует 1/0 и независимо сравнивает модели и reasoning прогретого ответа с обнаруженным каталогом. Базовый инструментированный tree `ba8e46b9193046c7b2c86f7dc446468c04860fe9`, вариант с кандидатом `3b1e9e3667643907881f207d0115dca43e76177e` по отдельной строгой сверке автора. Это проверяемая постановка, не пройденный нативный тест и не часть товарного патча.

## Ограничение стенда

301 916 160 Б свободно на workspace и 37 543 936 Б на tmpfs при подготовке доказательства. Ниже порога 350 МБ и нет места для сохранения действующего ELF на tmpfs. Без пересборки, удаления, переноса, запуска тестов или изменения разрешений. Кандидат остаётся только кандидатом.

Контрольные суммы:
89056762e1ea63558a4a5efecb6e2850be0694545eeae8cb6a41e45119f3172f  published-candidate.patch
e502d236a57da91ef2daf482dcc00e4e09001295d2b7a5920b372b6dad6c5ee1  index-proof.log
830a000dbf994b51e0a3d882bdb180e63a757adfb381843d367b76b724ec3a57  space.log
