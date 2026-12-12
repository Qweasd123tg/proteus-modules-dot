# Proteus: минимальный ход с инструментом

**Новая проверка:** [отказ и продолжение той же сессии после штатного перезапуска](evidence/restart-98838d47/README.md), 9/9. Ниже исходная карта и предыдущий запуск ACP.

**12 декабря 2026. Карта исходников, не результат запуска агента.** Сравнивать с маленьким харнесом стоит по одной операции: модель предлагает записать файл → решение пользователя → проверка файла и журнала → повторное открытие и продолжение. Для этого уже есть короткий цикл. Переписывать отдельный демонстрационный рантайм не нужно.

| Срез | Ревизия исходников |
|---|---|
| Core | `98838d476ace06e71c811e0b7190161ccac9db16` |
| Modules | `1abd7ae347f75ec96ec77b9d9a7d510e78b1cc23` |
| Desktop | `89abefead52cc763f051b9f246d13bf6fb0e7d12` |
| Extensions | `23d8b483da50b028e20515689f833b572808619c` (для будущей сверки поставки) |

## Где проходит граница

[Сборка тестового профиля ACP](https://github.com/Proteus-harness/Proteus-core/blob/98838d476ace06e71c811e0b7190161ccac9db16/crates/proteus-core/tests/acp_server/fixture.rs#L31-L69) поднимает отдельный процесс Core: `fake → coding.single_loop → ask_write → direct_patch`, хранение JSONL. Это специально собранный профиль, не пользовательские настройки.

* [Модель](https://github.com/Proteus-harness/Proteus-modules/blob/1abd7ae347f75ec96ec77b9d9a7d510e78b1cc23/model/model-pack/src/fake.rs#L150-L153) на запрос `apply_patch` предлагает создать `smoke.txt`.
* [Цикл](https://github.com/Proteus-harness/Proteus-modules/blob/1abd7ae347f75ec96ec77b9d9a7d510e78b1cc23/workflow/coding-workflow/src/single_loop.rs#L39-L87) передаёт вызов хосту и принимает результат. В этом файле 135 строк, в [адаптере инструмента](https://github.com/Proteus-harness/Proteus-modules/blob/1abd7ae347f75ec96ec77b9d9a7d510e78b1cc23/tool/direct-patch/src/tool.rs#L38) 92. Это не размер исполняемого харнеса: общий код модели, вызова, транзакции и хранилища остаётся за пределами этих файлов.
* [Core](https://github.com/Proteus-harness/Proteus-core/blob/98838d476ace06e71c811e0b7190161ccac9db16/crates/proteus-core/src/core/bound_tools.rs#L382-L523) принимает решение о запуске. Удалять эту границу ради короткого цикла нельзя: без неё ответ модели стал бы разрешением на запись.

## Какие проверки уже написаны

| Проверка | Что требует существующий тест | В этом проходе |
|---|---|---|
| Запись | [ACP](https://github.com/Proteus-harness/Proteus-core/blob/98838d476ace06e71c811e0b7190161ccac9db16/crates/proteus-core/tests/acp_server.rs#L78-L160): до решения файла нет; после `allow_once` есть ровно `smoke\n`, подтверждённое решение и один успешный результат с тем же ID. | Не запускалась |
| Отказ | Тот же ACP-тест: `reject_once` и неизвестный вариант оставляют файл отсутствующим. В журнале отказ и один неуспешный результат. Само завершение хода ещё не означает запись. | Не запускался |
| Восстановление | [Portable](https://github.com/Proteus-harness/Proteus-desktop/blob/89abefead52cc763f051b9f246d13bf6fb0e7d12/scripts/smoke_portable.py#L343-L417): другая сборка профиля, CLI с fake-моделью → новый HTTP-процесс → `/resume` и `/history` без изменения байтов → `/send` с сохранением исходного префикса журнала. | Проверено только сравнение байтов |

**Пробел:** это разные профили и запуски. Они не доказывают, что после отказа и перезапуска в той же сессии запись не появится. Нужен повтор обоих исходов с сохранением того же каталога сессии, проверкой файла, исходных байтов и количества результатов исходного ID после продолжения. Сравнивать с малым харнесом следует на тех же исходных данных и при том же наборе гарантий. Отсутствующую возможность отмечать отдельно, не считать её более быстрым исполнением.

## Почему не взят готовый тест трёх профилей

[profile_tool_smoke.py](https://github.com/Proteus-harness/Proteus-core/blob/98838d476ace06e71c811e0b7190161ccac9db16/examples/performance/coding-harness/profile_tool_smoke.py#L98-L164) проверяет два успешных результата, содержимое файла и успешное завершение. Он **не автономен**: до замены модели [общий адаптер](https://github.com/Proteus-harness/Proteus-core/blob/98838d476ace06e71c811e0b7190161ccac9db16/examples/performance/coding-harness/adapters.py#L64-L74) обращается к профилю OpenCode Go. Нулевое число платных запросов не означает отсутствие потребности в учётной записи. Этот путь не запускался.

В Codex и Pi проверка заменяет параметры `codex_policy` для пробных команд. В исходных профилях в `ask_before` соответственно стоят `exec_command` и `write`. OpenCode использует другую политику. Для автономной проверки нужно отделить подготовку фиктивной модели от подготовки провайдера, оставляя штатные решения и события неизменными.

## Воспроизводимость

Сверены с Git 22 файла. Проверены синтаксис 12 Python-файлов и три TOML-профиля: выбор JSONL, по одному экспорту выбранных workflow и policy, обе пробные команды в списке разрешённых к показу инструментов. [Две штатные проверки](https://github.com/Proteus-harness/Proteus-desktop/blob/89abefead52cc763f051b9f246d13bf6fb0e7d12/scripts/test_release_smoke_report.py#L183-L213) сравнения байтов прошли: совпадение и дописывание на границах блоков, ошибка чтения хвоста. Запуск из Desktop:

```sh
(cd scripts && python3 -B -m unittest -v test_release_smoke_report.SmokeJournalSnapshotTests)
```

Подходящей готовой поставки с подтверждённым составом не было. Перед нативными прогонами сверить ревизии и чистоту всех четырёх источников в `share/release-sources.json`, сохранить SHA-256 архива и исполняемых файлов. Для ACP указать сборку Core и отдельные пути и контрольные суммы reference и session-storage. Команды для следующего прохода, **не выполнялись**:

```sh
# Core, с локальным Proteus-modules и подготовленными зависимостями
python3 scripts/test.py -p proteus-core --test acp_server approval_allow_deny_and_invalid_option_use_the_runtime_policy_path -- --exact

# Desktop, с проверенной поставкой и совпадающими исходниками расширений
python3 scripts/smoke_portable.py "$ARCHIVE" --extensions-source "$EXTENSIONS" --report "$REPORT"
```

Выводов о скорости, ОЗУ, числе успешных действий агента или превосходстве над другим проектом нет.

## Дополнение: нативная проверка записи и отказа

После исходной сверки собраны из зафиксированных Core и Modules два локальных тестовых воркера. Целевой ACP-тест на чистом Core и на Core с одним 0031 прошёл в обеих сборках, по 1 тесту с тремя отдельными сессиями: разрешение, отказ и недопустимое решение. Изолированный HOME и временный workspace, без обращения к живой модели. При разрешении файл ровно `smoke\n`; при двух остальных исходах файла нет. В журнале цепочка Requested → ApprovalRequested → Resolved с одним ID и ровно одним результатом в каждом сценарии.

Отдельно сверены SHA-256 воркеров Modules:
- reference: `e6733c56c0fa5333224c9c0a6e745a3ff5e554ca90e3bfe50fbf31f188f8881b`;
- session-storage: `5d886d21ada802b4391a445fb7a8b1fde22d78b4cf1c4a725e49e04b091a5cb5`.

Сам тест запускался через `cargo test --locked --offline -p proteus-core --test acp_server approval_allow_deny_and_invalid_option_use_the_runtime_policy_path -- --exact --test-threads=1` с явными путями к этим двум воркерам. Это не проверка отказа **с последующим перезапуском той же сессии**, не полный Desktop и не сравнение времени работы харнесов.
