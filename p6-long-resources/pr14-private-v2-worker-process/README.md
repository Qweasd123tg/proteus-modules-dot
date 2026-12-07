# P6 — опциональный SQLite opaque/v2 поверх частного SDK-канала

Два патча на исторические Core contracts/SDK и Modules worker. В этой серии закрытый SQLite backend проверен через настоящий отдельный процесс SDK-воркера. Это не часть обычной headless-сборки и не подключение к штатному запуску Core.

| Порядок | Основание → дерево кандидата |
|---|---|
| 0001 Core contracts + SDK | `9989b11fda8fa8e14eb35fa0f5c88756af50f479` → `8430df9b2b9d2ed9d5a1d1766eee981a327c1551` |
| 0002 Modules worker + test | `a4840811ad6190406661b02d6151b3eee5c77d9b` → `239c6b7555d124dc304d37823b9767bfe319fc42` |

Основание Modules — патч `0001-private-sqlite-opaque-result-backend.patch` на `514a470985cd13473e3a8b7d5d915c087f1f8f01`. Координированная сборка должна связать Modules с локальными патченными Core SDK, contracts и остальными Core-зависимостями, как в старой лабе. Структурная правка Cargo.lock добавляет только уже присутствующую libc к worker package; синхронизируйте её и в подготовленном coordinated lock. Точные деревья, двоичные файлы и зависимости отмечены в [worker-verification.json](worker-verification.json) и [contracts-sdk-verification.json](contracts-sdk-verification.json).

**Что меняется:** только явно включённый Cargo feature `private-opaque-record-store`, внутренний control `sqlite-opaque-result-v2` и config tag `sqlite-opaque-result/v2`. Это новая закрытая форма сообщений, **не** расширение парсера `RecordStoreFormat` v1 (он по-прежнему отклоняет новое значение). Значение базовой версии RPC и уже существующий private ACL `record_store/v1` остаются прежними; дополнительная проверка выбирает ровно один SQLite экспорт с пустыми host features. Вызовы только `append_accepted` и `accepted`, без callbacks/дополнительных прав. SDK стандартного режима по-прежнему не знает этот private слот. Generic proof fixture не устанавливается ни через default, ни через обычный SessionStorage.

**Данные:** отдельные строгие init/append/read/outcome без путей; запуск берёт уже одобренный CWD из механизма прежнего частного binding. В create mode тело 1–64 КиБ проходит проверку канонического padded base64 и ограничения декодирования; read не принимает append; узкая квитанция привязывает точные operation/seq, SHA и длину. Ограничение на декодированные данные не меняет общий JSON frame limit SDK. SQLite адаптер проверяет выданную журналом ссылку и тело по одному checked descriptor; опциональный рабочий режим использует `O_NOFOLLOW | O_NONBLOCK`. Доступ не выходит за исходную доверенную инсталляцию и не обещает защиту, если злоумышленник может переписать сам доверенный sqlite журнал.

**Команды для повторения на подходящем стенде:**

```sh
# Исторический Core с патчем 0001:
cargo test --locked -p proteus-contracts --features private-opaque-record-store opaque_wire_is_closed_bounded_and_not_a_v1_layout
cargo test --locked -p proteus-module-sdk --no-default-features --features private-opaque-record-store opaque_sqlite_init_is_separate_from_v1_and_standard_workers
cargo test --locked -p proteus-module-sdk --no-default-features --features private-opaque-record-store fixed_storage_entries_do_not_admit_each_other_or_standard_workers

# Modules после патча backend и 0002, с согласованными зависимостями Core:
cargo test --locked -p proteus-session-storage-module --no-default-features --features private-opaque-record-store --test private_record_store
cargo test --locked -p proteus-session-storage-module --no-default-features --features private-opaque-record-store --test record_store_process
```

Новый process-тест использует настоящий бинарник исторического SDK-воркера и тот же тестовый host, что старая серия. Проверяет несовместимость v1/v2/ordinary startup; читает только первый байт успешного ответа, гасит и дожидается writer без прикладного ACK. Новый процесс открывает ту же SQLite запись без переданных байт или хеша, возвращает исходные два байта; попытки записи через read-only, чужой scope, низкий cap, путь аргументом и посторонний метод отклоняются. Он прошёл, вместе с двумя соседними процессными тестами прежнего пути. Нативные результаты: contracts 1/1 через публичный API тестового crate, SDK 2/2, процессный воркер 3/3. На нашем стенде использовался rustc с согласованными проверенными зависимостями (worker и тест собраны из точных деревьев), а не полный Cargo-прогон. Полный исторический libtest contracts отдельно упёрся в старую ошибку импорта Mutex в другом тестовом модуле; она не правилась и не относится к шестёрке выполненных проверок.

Дальше отдельный маленький шаг: настоящий Core lab launcher/issuer для v2 (не runtime config), его проверка через worker вместо тестового host, проверка отсутствия широких прав при reopen; затем JSONL и правила retention/GC. Не считать данный пакет продовой функцией или проверкой на потерю питания.
