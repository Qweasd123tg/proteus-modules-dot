# P6 / PR15: один контракт чтения для Core и Modules

Тип результата, ограничения размера и три состояния чтения теперь определены в `proteus-contracts`. SQLite-реализация следует этому контракту, а читающий код не зависит от SQLite и не получает возможность записи. Ошибка чтения остаётся ошибкой, а не превращается в «задача не найдена». Не менялись схема базы, журналы чатов, формат IPC, разрешения или команды приложения.

| Патч | Точная база → результат |
| --- | --- |
| Core 0001 | `b657bfd7cbf9f11ad3853893392ffa1afe95f492` → дерево `9a57eff17aa6541d2b9d9b9a59d6aecbcd9838a7` |
| Modules 0003 | `ecb475ea49769dac060123b209f2fa4f4916dc21` + [Modules 0001](../pr15-owner-result-store/README.md) + [Modules 0002](../pr15-owner-result-admission/README.md), дерево `ca7662d9cea35718b7fab31af8e1b1f47210fa30` → `aeeb1343a23fa026d44d5f788efad729f4a446cc` |

Core 0001 также проходит `git apply --check` на `058bf7ffea5f9e2a661028f47318dd9da84c7d3b`. Нативная проверка ниже относится к закреплённому `b657bfd`, не к обеим версиям Core.

Для проверки точных исходников в отдельной копии Modules подставлены шесть локальных путей к патченному Core вместо исходного git-пина. У проверочного lock изменён только источник этих шести пакетов: версии, контрольные суммы и зависимости прежние. Эти локальные изменения **не входят** в патчи. `local-sources.py <Modules> <Core>` выполняет и проверяет подстановку в одноразовой копии.

## Что прошло

Rust/Cargo 1.95.0, `--locked --offline -j 2`. **8/8 нативных тестов**: один перенесённый тест предела размера в contracts, четыре теста нового SQLite-хранилища и три обычных проверки истории. Патчи снимаются обратно без изменения базовых файлов. SHA-256 ELF: contracts `193afde285513929d44f5d1f944d7f990c5b52d069c01eee8fa1fef715f3cfc1`, Modules `42d8672adfbf44552a9c525dcf5beee83a2b27bd099845708de70d52af06c72c`.

Пример открывает SQLite только на границе; проверяющая функция получает `&dyn ExecutionResultReader`. Писатель завершился штатно, отдельный процесс через общий контракт прочитал A → B → A = 5 → 11 → 5, «принята без итога» и «неизвестна». Файл базы побайтно совпал до и после чтения, а также с прошлой версией того же теста (SHA-256 `2c4ac8f4b3ce427969c7ccc37ad4709a9bbc1d53c6efc5c493791c403d6d4cd7`). ELF примера `ed1e985fe0381c019b4d2d1eccaafc9a655e535c4515694a1fd4fb2d182faf6a`.

Для повтора: применить патчи, выполнить `python3 local-sources.py <Modules> <Core>`. Затем в Core — `cargo test --locked --offline -j 2 -p proteus-contracts --lib contracts::execution_result::tests::inline_bounds_apply_to_encoded_bytes -- --exact`; в Modules — `cargo test --locked --offline -j 2 -p session-storage --lib execution_results::tests::`. Пример положить в `storage/session-storage/examples/`, собрать `cargo build --locked --offline -j 2 -p session-storage --example result_store_process_fixture` и проверить [тем же сценарием двух процессов](../pr15-owner-result-admission/run-separated.sh).

**Открыто:** API приложения ещё не подключено к этому контракту. Отдельный тестовый читатель не является Core; это не проверка запуска задачи или графики.
