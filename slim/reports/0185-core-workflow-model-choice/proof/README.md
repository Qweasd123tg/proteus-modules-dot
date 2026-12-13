# Повторная проверка

В изолированных копиях Core используйте базу из отчёта и эту же базу с патчем. Для красного теста в базу переносится только новый тест в `crates/proteus-core/src/app_server/config_builder/tests/model_names.rs`, без исправления. На полном стенде из корня каждой копии с совместимым соседним Modules (`a7728b7a` или явный PROTEUS_MODULES_SOURCE) можно запустить:

```sh
./scripts/test.py -p proteus-core --locked --lib -- --test-threads=1 --exact $(cat /path/to/proof/tests.txt)
```

На ограниченном стенде вместо линковки полного AppServer получены два тестовых входа: загрузчик без серверных транспортов и вход конфигуратора с исходными models, transaction, persistence, inline_source, behaviors и тремя группами сохранения. Повтор с полным Cargo не заявляется.

Для двух матриц в каждой отдельной копии только на время диагностики подключите `roundtrip.rs` как `app_server/config_builder/tests/arch32.rs` через `mod arch32;` в `tests.rs`. Соберите тестовые бинарники, например `cargo test --locked -p proteus-core --lib --no-run`. Передайте их абсолютные пути в $BEFORE и $AFTER. Скрипты на Python 3.11 сами создают временные синтетические файлы и запускают только именованный тест. Используются штатные десериализация запроса, блокировка, проверка, запись и перезагрузка. Сборка компонент, переключение живого профиля и HTTP в этом входе не выполняются.

```sh
python3 -B proof/verify.py "$BEFORE" "$AFTER"
python3 -B proof/mixed.py "$BEFORE" "$AFTER"
```

Для отдельного сравнения загрузчика — [методика и исходные файлы #0183](https://github.com/Qweasd123tg/proteus-modules-dot/tree/382ed58850c298ce6f83648c234f85e868125782/slim/reports/0183-core-model-role-metadata/proof): те же `cases.py`, `loader_probe.rs`, `base/configs` и совпадающие наборы зависимостей. После получения `lab/base.trace` и `lab/src.trace` вместо полной эквивалентности запустить `python3 -B proof/compare.py`: проверяет точные допустимые различия.
