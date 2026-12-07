# P6: закрытая проверка Core launcher → настоящий SQLite opaque/v2 worker

**Патч проверен в Linux: 3 из 3 нативных тестов Core.** Исторический Core `8430df9b2b9d2ed9d5a1d1766eee981a327c1551` (с патчем Core wire) → `16387d0da55656f0fc9a18ad0e40b2411e3f8152`. Перед запуском нужен отдельно собранный worker Modules `239c6b7555d124dc304d37823b9767bfe319fc42`, feature `private-opaque-record-store`. Точная локальная сборка ELF 24 036 232 Б, SHA-256 `5455affc926c5a1474cdce9e9992c1833bb96621b5bcf161aca33e7d8a75bb96`. Ранее этот worker прошёл 3/3 теста Modules с отдельным test host; эти отдельные тесты не входили в подсчёт Core.

- Общая узкая функция запуска оставляет тот же `ProcessComponentLauncher`, `ProcessExportBinding`, закрытый `AUTHORITY`, проверку приватной рабочей папки и v1 запуск. Служебный v2 selector нельзя задать через `AppConfig`, allowlist или процессные запросы. Он компилируется только в Unix-тесте с отдельным opt-in feature. Не добавлены обычный CLI, манифест, публичная команда или источник разрешений.
- Тестовый владелец выбирает тот же приватный root/worker и жёстко заданные scope, log/execution/generation и operation ID. Writer выдаётся только с `CreateNew`, принимает один bounded результат и потребляется даже при ошибке; status-reader создаёт новое соединение с `OpenExisting` и не имеет метода записи. Ветка v1 сохраняет свои типы, методы и флаги; раздельность SQLite v1/v2 проверяет тест.
- При обычном подтверждении клиент проверяет точную квитанцию и сверяет исходные байты. При потере ACK Core получает ошибку транспорта без повторной попытки. В единственном тестовом реле Python с неизменным рабочим каталогом проходит реальный initialize и настоящий append к тому же нативному worker. Реле не создаёт RPC-ответов: отбрасывает только успешный ответ на точный append, закрывает stdin реального writer, дожидается его выхода и лишь затем закрывает транспорт Core. Новый Core broker запускает другой реальный worker **напрямую**, только для чтения. Никакие ожидаемые байты, SHA или квитанция writer в read-only соединение не передаются, результат сравнивается уже после чтения.
- Реле моделирует отсутствие ACK у Core; оно видит полный ответ writer и закрывает stdin. Это не имитация выключения питания, не убийство процесса до первого байта ACK и не тест перезапуска процесса **самого Core**. В нормальном вызове реле нет. Продуктовый issuer, retention/GC, JSONL и реальная установка остаются вне этого среза.

## Воспроизведение нативной проверки

В отдельной копии исторического Core с заранее собранным проверенным worker и кешем зависимостей:

```sh
test "$(git write-tree)" = 8430df9b2b9d2ed9d5a1d1766eee981a327c1551
git apply --index /path/to/0001-private-opaque-core-launcher-witness.patch
test "$(git write-tree)" = 16387d0da55656f0fc9a18ad0e40b2411e3f8152
export PROTEUS_TEST_OPAQUE_STORE_WORKER=/absolute/path/to/proteus-session-storage-module
test "$(sha256sum "$PROTEUS_TEST_OPAQUE_STORE_WORKER" | cut -d' ' -f1)" = 5455affc926c5a1474cdce9e9992c1833bb96621b5bcf161aca33e7d8a75bb96
export PROTEUS_TEST_OPAQUE_PYTHON=/usr/bin/python3
cargo test --offline --locked --no-default-features -p proteus-core --lib \
  --features private-opaque-record-store-witness opaque_record_store_witness:: -- --ignored --test-threads=1
cargo test --offline --locked --no-default-features -p proteus-core --lib \
  --features private-opaque-record-store-witness normal_catalog_and_environment_cannot_admit_private_store
```

Первый target должен выполнить именно 2 ignored-теста, второй 1. Не заменять этим проверку обычного режима. При прямом rustc необходим согласованный граф crate identities: Modules ранее собран на обновлённом contracts `8430df9`; для Core помимо contracts нельзя использовать находящиеся рядом исторические зависящие от contracts rlib без сверки/пересборки. Проверка источников в этом проходе: rustfmt --check четырёх Rust-файлов, AST Python, diff --check, apply с обратным и повторным применением к exact index; см. `tree-receipt`.

Точное итоговое дерево Core было извлечено из Git и сверено до и после сборки. Cargo `--offline --locked --jobs 1`, без стандартных features, с одним явно включённым закрытым witness. Запуск двух процессных тестов и одного контроля обычного каталога завершился успешно. Обычный продукт не переключался; тестовый private issuer, открытие базы новым воркером при прежнем процессе Core. Полный suite и Portable не прогонялись. [Отчёт](verification.json).
