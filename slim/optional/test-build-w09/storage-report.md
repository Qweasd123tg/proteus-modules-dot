# Session Storage: один тестовый адаптер вместо двух

Проверено на Linux x86_64 с Rust 1.95.0. Modules `b8f6191a004db2362daf55e840bc3f1b96382952`, Core SDK по Cargo.lock `0aadcacdc81b05a21e12ae604ea06f9e8f7a1f8d`. Серия Dot `a724d0de5771e3d4a3f6a6c1d37bae72529fdfac`: 22 патча Modules, номера 0006, 0007, 0008, 0012, 0014, 0019, 0020, 0021, 0023, 0024, 0025, 0029, 0035, 0036, 0037, 0038, 0039, 0040, 0044, 0048, 0050, 0053. Отдельное исправление импорта #0050 не входит в патч.

SHA-256: `cad82dab3eda4b03cf487b63fab72af39e97e3929c2aea358e370de1f55fa565`. Только два файла в `components/session-storage-module/tests/`: +196/−235, итого −39 тестовых строк. Никаких правок рабочего кода, транспорта, перечня фич или Cargo.toml.

## Что именно объединено

Два корневых интеграционных теста отдельно подключали одни и те же 527 строк `src/display_reply.rs`. На сборке они дважды компилировались и линковались как тестовые цели, сверх обычной сборки воркера. Проверка компактных результатов инструментов перенесена под исходным именем в `display_reply`. Теперь один генератор строк контролирует и длину, и вместимость; уже существовавшая локальная сверка сериализованных байтов используется ещё в пяти местах. Отдельные пути writer, проверки ошибок сериализации и прямые проверки адресов оставлены на месте.

Локальное изменение совместимости: старый селектор `--test tool_result_reply` больше не существует. В четырёх репозиториях исходников, CI, скриптах, документации и Dot не найдено вызывающего его сценария. В Dot есть историческое упоминание предупреждения W08, не команда запуска. Внешние пользовательские скрипты проверить невозможно. Для запуска только перенесённого теста:

```sh
cargo test --locked -p proteus-session-storage-module --test display_reply transfers_only_owned_compact_tool_leaves_on_existing_reply_routes -- --exact
```

Имя функции не изменилось. Проверены прежняя команда на исходнике и новая после переноса: в каждой выполнен один тест. Штатная цель CI `scripts/test.py full` выбирает всю рабочую область; в этом проходе запускался конкретный пакет, не вся область. Поиск ссылок: Modules на указанном SHA, Desktop `89abefea`, Core `98838d47`, Extensions `23d8b483`, Dot на указанном SHA без исторических файлов патчей. Отдельно проверены маршрутизация `scripts/test.py`, файловые фильтры и инструкции в `storage/session-storage/README.md`.

## Проверки

- `git apply --check --whitespace=error-all` на исходном и собранном стеке, обратное применение и идентичность исходным байтам; rustfmt 1.95.0 и 1.100.1. На обеих сторонах `cargo fmt -p proteus-session-storage-module -- --check`, `python3 scripts/catalog.py --check`, каталог из 21 модуля.
- `python3 scripts/test.py -p proteus-session-storage-module --offline --locked -j1 --all-features -- --list`, затем те же параметры с `-- --test-threads=2`. Было 13+2+15+4+1, стало 14+2+15+4, обе стороны 35/35. Так же проверено с `--no-default-features`: 19/19 с каждой стороны. С отдельно добавленным исправлением #0050 на итоговой версии: 35/35 без предупреждений. Все совпадения по полным именам функций, не только по сумме.
- Дополнительная инструментированная копия тестов отдельно от обычной сборки: перед каждым реально выполненным `assert!` и `assert_eq!` записывались имя теста, вид и выражение, затем исполнялся исходный макрос std. 533/533 совпадений в порядке внутри каждого теста. Нормализованы пробелы и единственное локальное имя `wire` → `actual` в сравнении сериализованных ответов. SHA-256 последовательности `81c2c8a2aff8b0b60a7387ab19dc4e941df398ea21feeb9eabeaafd3377ce630`.
- Для 14 тестов адаптера совпадающий сортированный список по одному полному имени на строку, UTF-8 с LF: `c109e8448de2dbe29c51699c2c12beb0534c4d342b9f844aa866b0561ccfaeca`.

## Локальная пересборка тестов

Один закреплённый логический процессор, прогретые зависимости, один job, без инкрементальной сборки, debug info выключена, 8 codegen units в профиле test. `cargo test --locked --offline -j1 -p proteus-session-storage-module --all-features --no-run --message-format=json`. Проверялись имена реально пересобранных целей и хеши обоих наборов тестовых ELF. При конкуренции за блокировку Cargo или старом файле в общем target вся такая пара исключалась и заново выполнялась в том же порядке, без отбора по скорости. Четыре принятые пары для каждой строки: до/после, после/до, после/до, до/после. Числа ниже в хронологии запланированных пар, а не в порядке скорости.

| Изменённые входы | До, с | После, с | Медианы до → после, с |
|---|---|---|---|
| Все тесты ответов | 1.0751, 1.2125, 1.3137, 1.0361 | 0.6785, 1.0036, 0.8123, 0.6622 | 1.1438 → 0.7454 |
| Общий адаптер, включая воркер | 2.3708, 2.6827, 3.0687, 2.3004 | 2.1719, 2.2954, 2.3798, 2.5174 | 2.5267 → 2.3376 |
| Только тест результатов инструментов | 0.5435, 0.4551, 0.8673, 0.4377 | 0.6969, 1.1009, 0.6676, 0.6260 | 0.4993 → 0.6823 |
| Только прежние тесты display | 0.9535, 0.9686, 0.8359, 0.7994 | 0.7201, 0.8062, 0.6769, 0.7435 | 0.8947 → 0.7318 |

При одновременной пересборке тестов ответов локальная медиана снизилась на 34,8%, но изменение только маленького теста теперь затрагивает всю цель, на этом стенде получилось на 36,6% дольше. Размер самих тестовых ELF 5 335 152 + 4 416 144 → 5 386 728 байт. Эти величины не относятся к RAM, размеру приложения или времени сборки всего проекта.

## Имена 14 тестов после слияния

```text
ack_and_status_move_the_same_record_payloads_as_pages
completed_stream_message_uses_the_same_owned_part_encoding_as_history
context_reply_moves_only_compact_content_and_preserves_exact_wire
file_reference_content_moves_only_when_already_compact
metadata_ack_moves_text_without_retaining_array_slack
model_exchange_acks_move_messages_without_changing_wire
non_utf8_context_path_keeps_serde_error
parsed_tool_text_moves_independently_in_messages_and_journal_rows
raw_tool_arguments_keep_exact_provider_bytes_without_retaining_spare_capacity
reasoning_reply_moves_only_compact_strings_and_preserves_exact_wire
recorded_model_request_moves_messages_and_keeps_exact_wire
recorded_model_response_moves_messages_without_changing_wire
recorded_tool_call_keeps_original_spelling_and_moves_only_tight_large_strings
transfers_only_owned_compact_tool_leaves_on_existing_reply_routes
```
