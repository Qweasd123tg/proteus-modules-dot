# Core: штатная проверка отложенного запасного каталога

Dot `ff9fad9e345db10d766b8f294425bd2a5f610d79`, `coupling/candidates/core-defer-discardable-active-catalog-fallback.patch`, Git blob `bec55e05aed121de855dbf84d97c80a86eaa04e3` (2696 Б), SHA-256 `89056762e1ea63558a4a5efecb6e2850be0694545eeae8cb6a41e45119f3172f`. Скачанный вариант побайтно совпал с проверенным кандидатом. Core upstream `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, вход +29 `0253a0e0c58ff4ddd42e2d9011b74e8523ebc057`, выход +30 `27701414428527ea5996d2b1f8a8b3d06cf954d6`. Строгие применение и обратный check прошли, рабочие файлы совпали с индексом. Cargo.lock прежний (Git blob `f838a4ce2a2b5044ec95d17f51b105d93b604f19`). Только два файла product diff; счётчик и другие диагностические изменения не применялись.

| Штатный тест | Результат |
|---|---:|
| `configured_projection_preserves_alias_order_route_identity_and_live_model` — порядок, провайдеры, текущий выбор и равенство настроенной локальной проекции | 1/1, 0,00 с |
| `local_config_remains_available_while_external_catalog_is_loading` — холодный Local не ждёт каталог; обычный ответ после снятия блокировки показывает обнаруженную модель | 1/1, 0,15 с |
| `model_setting_can_acknowledge_before_the_inactive_catalog` — Active и тёплый Cached, подтверждение выбора из другого чата без повторного запуска каталога | 1/1, 0,22 с |

Тёплый `cargo test --offline --locked --jobs 2 -p proteus-core --lib --no-run` с Rust 1.95.0 пересобрал Core за 1м22с. Из нового ELF прошли 3/3; HOME/временные данные изолированы, метаданные модели имитирует локальная Python-фикстура, реальный провайдер или инференс не запускались. Штатные тесты проверяют совместимость, не измеряют количество отброшенных построений. Доказательство пропуска работы — отдельное авторское изолированное сравнение, не вторая нативная сборка.

В существующем workspace после узкой очистки владельцем другого старого target было достаточно места. Эта проверка ничего не удаляла; резерв оригинального +29 сохранён побайтно на том же разделе. Не запускались полный suite, Portable, внешний HTTP или публикация.

Контрольные суммы:
89056762e1ea63558a4a5efecb6e2850be0694545eeae8cb6a41e45119f3172f  published-catalog-candidate.patch
961d56d74b75a86f7e7bb2b3adecea2afd0d343582fba9d2ba4b0f9ba89dda58  trees.log
ecbe20df11f36567eecd797787bc5345e6af0f3d1e49ab13dcf0ba82045bf260  changed-files.log
99a74fe9a6e72126cf001105c825f1bd88fc12e0632b0d74b02d96bb60285d00  no-run.log
39f89ded5d9d901fcb09b1e7321da20e6be01bcf3a4e98fc22230401bf42b658  configured_projection_preserves_alias_order_route_identity_and_live_model.log
8ffb576a1112e5bbf3446d331c2cc39a34809f8fe7e7670ac497f6dccfea6340  local_config_remains_available_while_external_catalog_is_loading.log
c50bbf70c983fb3935478222fb1afb2cd60661194ad0f03da393ca7f38da5941  model_setting_can_acknowledge_before_the_inactive_catalog.log
ea88f4421d41e7db392a10cda2cd38c6adc02ee4ddf979ad65523ea4f13cb0ac  fixture-verification.log
c5e9792d033f9e8371eba500c122bbb904c23cb2bd2cdc97acfa6b4e5dc8ded2  prior-exe-preserved.sha256
Новый ELF: c416970e5053b666c0f741a03bf1c595ee92c471be1c5a44ec099909e56554cb
