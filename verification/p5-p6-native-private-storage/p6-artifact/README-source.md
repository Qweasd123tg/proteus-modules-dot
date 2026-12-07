# P6 — закрытый SQLite backend для принятого артефакта

**Тестовый адаптер, проверенный нативно.** База Modules `514a470985cd13473e3a8b7d5d915c087f1f8f01`, согласованная база Core `9989b11fda8fa8e14eb35fa0f5c88756af50f479`. Это исторический приватный RecordStore, не свежие Modules и не SessionStorage для чатов. Сверка точных деревьев и SHA — в `tree-receipt`.

Новый адаптер собран из существующих `LogSlot`, `SlotWriterLease`, проверки непрерывного префикса и общей записи journal/head. Хранит два закрытых факта в отдельном пространстве `record-store-opaque-v2` с форматом identity `sqlite-opaque-result/v2`. Принимает только один файл 1–64 КиБ, сам измеряет размер и SHA-256, синхронизирует файл и каталог до записи ссылки и head в той же существующей SQLite-транзакции. Ссылка занимает 180 байт; привязана к scope, log ID, execution ID, поколению и точному физическому номеру/ID операции. Новая инстанция `OpenExisting` открывает pinned readonly snapshot и не умеет дописывать. Следующий вызов на прежнем writer вернёт принятую квитанцию только для того же факта и прошедшего проверку тела. После потери ACK нужен read-only reconcile, не повторное исполнение.

Старые namespace, форматы identity, значения v1 и существующие сериализуемые типы не меняются. Общие механизмы создания DB и выбора внутреннего format tag извлечены в функции; прежние ветки вызывают их с теми же SQL и encoded rows. Явный private-conversation test target компилирует новый адаптер без регистрации (никакого нового RPC, публичного формата, default selection или разрешения). Подготовленный регрессионный тест проверяет ровно эту SQLite базу, отсутствие принятия до записи ссылки, неизменную повторную операцию, отклонение изменённого и чужого вызовов, независимое повторное открытие адаптера **в том же процессе**, предел чтения, работу прежнего SQLite namespace с теми же IDs и подмену тела. Эта проверка и два остальных теста бинарника исторического worker-libtest прошли.

Наложить и сверить дерево до подготовки зависимостей, затем настроить согласованный historical manifest/lock на стенде (этот патч их не правит) и запустить тест:

```sh
git apply --index /path/0001-private-sqlite-opaque-result-backend.patch
test "$(git write-tree)" = a4840811ad6190406661b02d6151b3eee5c77d9b
# Здесь настроить согласованный Cargo workspace на историческую пару деревьев.
cargo test --locked -p proteus-session-storage-module --no-default-features \
    --features private-conversation --test private_record_store \
    private_sqlite_opaque_acceptance_binds_real_prefix_and_preserves_v1
```

В приложенном прогоне rustc собрал тестовый бинарник из точного дерева исторического Modules с обоими private features, используя артефакты той же проверенной зависимости. Прошли 3 теста: новый SQLite-файл и два теста прежнего формата. SDK-wire и обычный production build с подключённым backend не проверялись. [Результаты](verification.json). Реальное прекращение writer до ACK и новый OS-процесс-читатель есть **только** у отделённого Python/SQLite прототипа `p6-durable-opaque-reference-nVcGjUwN`.

## Следующий связный шаг, без расширения прав

1. Общие Core contracts: закрытые distinct init/append/read-ответы для нового диалекта. Старые `RecordStoreFormat::SqliteExecutionLogV1` / `ExecutionLogInit` не переопределять и не менять смысл словаря. Решить выделение повторяемой codec части, сохранив canonical prefix verification. Оставить имена двух операций `append_accepted` / `accepted`, host_features/host_methods и стандартный слот неизменными; новый идентификатор допускается только явной private установкой. Жёстко ограничить тело ещё до выделения памяти для декодирования.
2. В Modules добавить отдельный `Store` variant / factory под существующим `validate_export`; в `main.rs`/SDK новая явная private ветка рядом с `run_sqlite_execution_log` (не менять выбор v1 и ordinary). В Core добавить закрытый запуск в `RecordStoreClient` и соответствующую ветку `record_store_control`. Развести write-once CreateNew и readonly OpenExisting. Production helper для stage должен получить narrowly scoped optional dependencies или сохранить безопасный файловый примитив; тестовые tempfile и path-based проверка не являются разрешением доступа. До установки проверить fixed-leaf no-follow на checked descriptor и неизменное доверенное владение директорией.
3. Перенести lab-gate с настоящими SDK-процессами: writer+host завершаются после commit до ACK, новый host+worker под тем же owner read-only возвращает ссылку и байты без fixture provider. Убедиться, что повтор не исполняет задачу, что установленный старый v1 читает только свой namespace, а новая версия не открывает чужой или подложный объект. Этот slice не покрывает JSONL, удержание/GC, shared product issuer и аварийное отключение питания.
