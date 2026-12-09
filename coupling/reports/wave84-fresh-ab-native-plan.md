# Wave 84 — точная нативная матрица Fresh off/on без реальных чатов

План, не реализация или запуск. Core `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`; повторить на Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c`, записанном у Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`. Dot `d16c575ca49d64cb4c3edea310bfa13989d10496`. Desktop-кандидат Fresh не применять: этот шлюз проверяет поведение известных CLI, не происхождение живого `PROTEUS_BIN`/PATH.

## Где расширить существующие фикстуры

- Положительный тест под новым узким integration target `crates/proteus-core/tests/http_fresh_startup.rs`, один сценарий `http_fresh_flag_preserves_new_chat_and_skips_saved_bootstrap`. В штатном `tests/cli_dispatch.rs:4–38` уже есть правильный способ взять *именно этот* `CARGO_BIN_EXE_proteus`; отрицательный `server http --new-session` остаётся там. Не добавлять module-dependent тест внутрь `cli_dispatch`: `scripts/test.py:153–165,189–202` специально не готовит модульные фикстуры в этом target, но готовит Reference и JSONL для положительного отдельного литерального имени. Дополнительный клиентский crate не нужен: если нужен небольшой помощник на проводе, использовать стандартный HTTP клиент Python с loopback, subprocess timeout и передачей только инертных fixture-адресов; форма готового HTTP smoke в Desktop `scripts/smoke_portable.py:179–221`. Не копировать весь smoke, его tool turn или fallback. Native тест Core должен оставаться самостоятельным.
- Существующие `tests/support/model.rs:18–44,69–109` задают один Reference fake ELF и один JSONL ELF, не загружают реальный провайдер. Использовать один и тот же сериализованный `model::config()` с неизменными fake ID, storage, состоянием пользователя и permission defaults во всех четырёх запусках; не приводить реальные провайдеры, инструменты, sidecars и сеансы в тест. Рабочую папку и временные профили создать заранее; ребёнку задать временные `HOME`, `PROTEUS_HOME`, `XDG_*_HOME`; удалить унаследованные `PROTEUS_HTTP_PREFERRED_SESSION` и профили/ключи реальных провайдеров из процесса. Бинарники фикстур — по точным абсолютным путям из runner, а не из пользовательского PATH. Сохранить среду, необходимую ОС для запуска локальных ELF; не использовать переменные приложения для выбора чужих профилей.
- Сохранённый тестовый чат создаётся напрямую, не через `/send`: `SessionStore::new(...)` + `append_history(new_thread_id(),None,[CanonicalMessage::text(User,"legacy A marker")])` как в Core `app_server/http/tests/addressing.rs:342–369` или `app_server/tests/startup.rs:72–88`. Это штатная сериализация истории, не её сетевая подделка. В каждой populated ветке использовать свой свежий config root, тот же канонический workspace, одинаковый тестовый ID/историю, выбранную через тот же публичный SessionStore; не предполагать совпадение абсолютных путей, mtime или байтов между разными корнями. Сбросить родительские SessionStore/fixture worker handles перед запуском ребёнка. Снять хеш старого журнала в каждом из его корней; если отдельная будущая проверка включает blobs, создавать их через штатный API и отдельно хешировать (обязательная минимальная plain-text фикстура blobs не создаёт).

## Одна операция, четыре входных состояния

Запускать каждый Core в новом процессе, не переиспользовать listener, on-disk кэш или temp profile. Единственная разница argv:
```text
proteus --config <temp-profile> --cwd <the-same-workspace> [--new-session] server http --port 0 --token <fixture-token> --ready-stdout
```
Разрешить только `http_ready` прежней формы (dynamic loopback origin), требовать конечный timeout/exit; собрать stderr в временный лог, не печатать token; завершить каждый процесс штатным `POST /shutdown` и ждать выхода, при failure cleanup также дождаться остановки. Монотонные отметки опциональны для диагностики блока, но это функциональная регрессия, не benchmark.

1. Сразу после готовности, **до** Desktop POST, запросить `GET /bootstrap` и `GET /sessions`; проверить относительные события по таблице. Для ветки populated read-side catalogue должен содержать сохранённый A при обоих режимах.
2. Выполнить ровно один эквивалент `fresh_core` Desktop `src/ui/workspace/startup.rs:255–265`: `POST /new-session` с `workspace` и без `source_session_dir` (адрес рабочей папки, не старого чата). Проверять отдельно transport статус и envelope `ok:true`, точный workspace и новый путь, не равный bootstrap или A. Для сопоставимости сделать тот же POST в baseline, **хотя** обычный Desktop Restore делает не такой вызов. Это сравнение эффекта CLI-флага при одинаковой последующей нагрузке, не сценарий изменений Restore.
3. Для открытого POST пути проверить `GET /history?session_dir=<url-encoded>` возвращает пустой transcript; `GET /sessions` не показывает пустой draft. Можно дополнительно сравнить выбранную модель и mode по `/config/local` для созданного POST пути, исключив случайные идентификаторы; не использовать catalog/network endpoints. Bootstrapped draft также остаётся отдельным и не материализован. Сравнить хеш старого журнала до и после POST, не требуя побайтных совпадений производных индексных cache файлов. Не делать предварительный `/resume`, который превратил бы cold A в уже открытый.
4. Потом, только в populated, явный `POST /resume(A)`. Должен вернуть A и прежний workspace, а строгий transcript после завершения проекции — прежний marker. Повторный resume того же A должен вернуть тот же адрес. Отсутствие старого живого handle до resume надёжно проверяется по roster в in-process тесте (ниже); socket вариант явно сравнивает доступное поле `activity` старой карточки: none у cold до resume, some у уже зарегистрированного A.

| Store / флаг | Bootstrap сразу после READY | Сохранённый каталог до resume | После Desktop POST |
|---|---|---|---|
| Чистый, off | Новый черновик | Пуст | Отдельный новый пустой чат; каталог остаётся пуст |
| Чистый, on | Новый черновик | Пуст | Та же семантика; не сравнивать случайные пути/ID |
| Населённый A, off | Ровно A | A с live activity | Новый черновик, A всё ещё live; прежний журнал |
| Населённый A, on | Новый черновик, **не A** | A с `activity:null` | Второй пустой черновик, A всё ещё cold; прежний журнал. Только явный resume открывает A |

Главный отрицательный контроль: удалить флаг из populated-on child argv, при этом проверка «bootstrap ≠ A и A cold» обязана упасть. Чистая пара должна совпасть по результатам: когда latest отсутствует, оба режима уже выбирают один и тот же тип draft. Ни одна ветка не отправляет turns и не запускает рабочие tools. Если нужна более узкая диагностика до socket-гейта, расширить существующий `app_server::http::tests::addressing::supervised_saved_chat_skips_unrelated_live_handle_and_keeps_launch_workspace`: вызов реального `launch_http_selected`, `HttpAppState::new_for_workspace`, текущие request helpers; сразу после создания состояния assert `all_servers.len() == 1`, после POST == 2, после resume в seeded-on == 3. У этого варианта нет CLI, listener или READY; нельзя выдавать его за нативный CLI A/B.

Готовые тестовые ELF и Rust toolchain использовать позже только при наличии на exact стенде. Предлагаемый запуск нового теста, **не выполнялся**:
```sh
PROTEUS_TEST_REFERENCE_MODULE=/abs/fixture-reference \
PROTEUS_TEST_SESSION_STORAGE_MODULE=/abs/fixture-jsonl \
python3 scripts/test.py -p proteus-core --offline --test http_fresh_startup \
  http_fresh_flag_preserves_new_chat_and_skips_saved_bootstrap -- --exact
```
Перед каждым запуском записать SHA Core, fake ELF и storage ELF; проверить, что это одна и та же пара фикстур и те же настройки для всех arms данного Core. Никаких portable, Desktop/GPUI, пользовательских хранилищ или удалённых сервисов. Даже четыре зелёных режима на обеих ревизиях не разрешают включать hard flag для стороннего backend: доказательство provenance/совместимости остаётся отдельным.
