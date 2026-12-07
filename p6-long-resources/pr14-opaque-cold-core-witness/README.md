# P6 / PR-04–05: чтение после выхода Core и воркера

**Только исходный кандидат.** Проверены форматирование, `git diff --check` и точное применение, снятие и повторное применение патча. Сборка, компоновка и выполнение нового теста не проводились. Это не продуктовый запуск и не изменение обычной конфигурации.

Исторический Core: дерево `16387d0da55656f0fc9a18ad0e40b2411e3f8152` → `d9ba5a0e9e95e383075ae93ee4158ad1648c11bb`. [Патч](0001-reopen-opaque-after-core-restart.patch) меняет только Unix-тесты с прежней закрытой feature. Старые два теста остаются под прежним селектором и повторно используют тот же проверяющий потерю ACK relay. Новый тест вынесен в отдельный модуль; его дочерний селектор предназначен только для родителя.

1. Core-писатель на настоящих launcher и SDK запускает уже проверенный SQLite-воркер. Тестовый relay принимает настоящий ACK после append, сверяет операцию, закрывает stdin воркера и дожидается его выхода с кодом 0. ACK в Core не пересылается.
2. Core-писатель проверяет, что ACK отсутствует и что воркер завершился, затем сам выходит с ожидаемым кодом 74. Родитель дожидается выхода Core до нового запуска.
3. Свежий процесс Core напрямую запускает воркер с доступом только на чтение. Для восстановления использует тот же каталог изолированного теста и закреплённый ID операции, не получает байты, хеш, ответ, дескриптор или квитанцию первого запуска. Возвращённые байты сверяет родитель. Закрытое разрешение по-прежнему выдаёт код теста, не каталог проекта или знание ID.

Используется синтетическая последовательность из четырёх байтов, не исполнение Program. Не проверяются штатный источник полномочий, внешние эффекты, повторный вызов Program, падение питания или Portable. Старые доказательства перезапуска SQLite-воркера относились к одному процессу Core; этот новый тест предложен для отдельного доказательства границы двух процессов Core.

## Когда есть место для одной сборки

На отдельной копии исторического Core, с точно закреплёнными исходниками и ранее собранным Linux-воркером Modules из дерева `239c6b7555d124dc304d37823b9767bfe319fc42`:

```sh
test "$(git write-tree)" = 16387d0da55656f0fc9a18ad0e40b2411e3f8152
git apply --index /path/to/0001-reopen-opaque-after-core-restart.patch
test "$(git write-tree)" = d9ba5a0e9e95e383075ae93ee4158ad1648c11bb
export PROTEUS_TEST_OPAQUE_STORE_WORKER=/absolute/path/to/proteus-session-storage-module
test "$(sha256sum "$PROTEUS_TEST_OPAQUE_STORE_WORKER" | cut -d' ' -f1)" = 5455affc926c5a1474cdce9e9992c1833bb96621b5bcf161aca33e7d8a75bb96
export PROTEUS_TEST_OPAQUE_PYTHON=/usr/bin/python3
cargo test --offline --locked --jobs 1 --no-default-features -p proteus-core --lib \
  --features private-opaque-record-store-witness -- \
  --exact process_adapters::config::opaque_cold_core_witness::opaque_cold_core_restart \
  --ignored --test-threads=1
cargo test --offline --locked --jobs 1 --no-default-features -p proteus-core --lib \
  --features private-opaque-record-store-witness opaque_record_store_witness:: -- \
  --ignored --test-threads=1
cargo test --offline --locked --jobs 1 --no-default-features -p proteus-core --lib \
  --features private-opaque-record-store-witness normal_catalog_and_environment_cannot_admit_private_store
```

Ожидаются соответственно 1, 2 и 1 фактически выполненных теста. Не запускайте отдельно `opaque_cold_core_child` и не заменяйте первую команду общим `--ignored`: без закрытых параметров родителя дочерний тест намеренно отклоняет запуск.
