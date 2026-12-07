# P0 / PR-01: хранение, перенос и приёмка

Точка отсчёта: [Core 339d1582][contract] и [Modules d6375cae][commit]. Этот ADR задаёт границы и проверки, не меняет production-код или формат сессии.

## Одна истина на каждый вид данных

- **Conversation** принимает историю, связи вызовов с результатами, checkpoints и compaction через предметную валидацию и commit. Сейчас `SessionStore` записывает их через выбранный `session_storage/v2`; строгий fold восстанавливает смысл журнала. Кэши, экранные проекции и уведомления не являются каноническими.
- **Kernel** владеет состоянием исполнения, dispatch, принятым terminal receipt, ссылкой на canonical result и отметкой о неизвестном исходе эффекта. Для независимого запуска это будущий `ExecutionLog/v1` с собственным `LogId`, без фиктивного SessionId/TurnId. После перезапуска результат читается без вызова Program/provider и без модели. Разговорный turn привязывает факты атрибуцией и domain commit, а не вторым запуском.
- **RecordStore** владеет физическим append/recovery, поколением writer, закреплёнными чтениями и blob mechanics, но не принимает предметных решений. Один writer на namespace; несколько lease handles одного writer допустимы. Внутренний порт хранения привилегирован, не проходит обычное middleware и не записывает событие о собственном append.

P1/PR-02 первым определяет нейтральный порт: точные LogId/формат/поколение, lease, expected revision, operation_id, append ACK/status, pinned snapshot/page и blob references. В него не входят CanonicalMessage, Turn и SessionLocator. PR-04 после PR-02 извлекает нынешний JSONL/SQLite engine, параллельно PR-03; PR-05 ждёт оба. Старый `session-storage` остаётся временным adapter с `SessionCodec21` и прежними folds; новый log ведётся в отдельном namespace, не в параллельной записи той же операции. PR-11 удаляет старый runtime adapter; reader codec21 остаётся только в converter. P0 не вводит боковой SQLite-файл или новый backend.

## Что уже работает

- [Контракт][contract]: `AcquireWriter`/`ReleaseWriter`, `StorageWriterLease {session, token, generation}`; `Commit` несёт `operation_id`, исходную ревизию (`session_seq` и `history_revision`), время, атрибуцию и entry. `CommitStatus(session, operation_id)` ищет ACK; `OpenSnapshot`/`ReadRecords`/`ReleaseSnapshot` работают по закреплённому префиксу. Кодек разговора сейчас использует operation ID как record ID; это не требование отождествлять оба ID в новом контракте.
- [Commit/Status][commit] сверяют прежний ACK с исходной ревизией, каноническим содержимым и атрибуцией; при ошибке append сбрасывается промежуточный fold. Status проверяет также суффикс за найденной записью в пределах snapshot. [Core writer][writer] на ошибке транспорта запрашивает status того же operation ID и проверяет identity ACK, но не повторяет эффект. [Writer acquire][lease] захватывает ownership и проверяет incarnation/generation/token.
- [JSONL][jsonl] синхронизирует запись (`sync_data`) и directory при создании файла до ACK. Reader сам не чинит хвост; recovery под writer может убрать оборванный хвост, но не считать законченный испорченный record «хвостом». [SQLite][sqlite] использует WAL, `synchronous=FULL`, транзакцию `IMMEDIATE`, проверку identity/sequence, уникальный record ID, BLOB payload, commit до ACK и `quick_check` при recovery.
- [Detached fixture][detached] пишет без ThreadId/TurnId, но создаёт `SessionStore` с новым SessionId. Это контроль совместимости, не независимый log. Запуск без SessionStore с no-op recorder также не доказывает durable result.

## Корпус и реальная проверка отказов

Команды из корней соответствующих закреплённых checkout. Выполнять на синтетических fixtures, без реальных ключей и провайдеров. В receipt фиксировать SHA обоих checkout, fixture binaries и результаты обеих реализаций. Это команды baseline, не заявление о проведённом прогоне.

```sh
# Modules: один StorageService corpus для JSONL и SQLite.
python3 scripts/test.py -p session-storage --locked --lib

# Core: настоящее взаимодействие с процессами Storage/Reference,
# заранее собранными из закреплённых Modules, с абсолютными путями.
PROTEUS_TEST_SESSION_STORAGE_MODULE="$STORAGE_BIN" \
PROTEUS_TEST_REFERENCE_MODULE="$REFERENCE_BIN" \
python3 scripts/test.py -p proteus-core --locked --test session_storage_swap
```

Переиспользовать [существующие Modules fixtures][cases]: lost ACK/reopen, одинаковый ID с изменённым payload, другое поколение/lease, неверный backend, pinned pages, torn JSONL и полный повреждённый record. [Core swap][swap] прогоняет холодное чтение и продолжение через оба process exports, проверяет неизменность fingerprint при чтении. Lost-ACK fixture пересоздаёт сервис в том же тестовом процессе. Это подтверждает дедупликацию и reopen, но **не** kill между синхронизацией и reply.

| PR-04/05: fault в отдельном временном логе | Условие прохождения |
|---|---|
| Kill до принятия и после долговечной записи до ACK. Поставить тестовые барьеры по обе стороны границы: JSONL partial tail / после sync; SQLite до commit / после commit до reply. | Частичный JSONL-хвост не становится record, незавершённая SQLite-транзакция не видна. После долговечной записи новый процесс возвращает единственный ACK по тому же ID, точный повтор не создаёт второй record. Появление полного валидного JSONL-хвоста до подтверждения сверять по фактическому сохранённому префиксу, не трактовать потерю ACK как rollback. |
| Устаревшие lease/revision, второй writer, другой LogId/формат, конфликт operation ID; append между страницами pinned snapshot. | Отклонение до изменения канонической записи; pinned pages остаются на своей ревизии. |
| Инертный provider пишет счётчик запуска. Kill до dispatch, после dispatch без ответа и после принятия domain commit до kernel receipt. | Не отправленное действие имеет ноль запусков; возможный эффект без подтверждения остаётся неизвестным, без повтора; принятый domain commit нельзя повторно исполнить для восстановления terminal. |
| Storage недоступен после ответа provider; crash после terminal до rich projection. | Не сообщать durable success без подтверждения. После terminal холодный reader возвращает canonical result/artifact и fallback без нового вызова provider. |

Внешний неидемпотентный эффект не становится exactly-once от local ACK. Допустима сверка по известной identity с владельцем эффекта или отдельное решение, но не автоматический повтор. Повтор commit/status использует ту же identity и исходную ревизию. Дедупликация входного события в PR-05 определяется объявленным `(source, event_id, contract)`, не хешем аргументов. Между независимыми логами и внешним эффектом нет общей транзакции; обязательные facts и result refs требуют общей поддерживаемой commit boundary либо явного recovery protocol.

## Offline cutover: PR-10 → PR-11

1. PR-10 готовит mapping schema21 на копии: сохранить идентичности, revisions, refs/blob hashes, transcript, tool bindings и usage. Не синтезировать отсутствовавшие dispatch/receipt; неизвестная обязательная semantics блокирует перенос.
2. PR-11 закрывает admission, ограниченно дожидается текущих операций, фиксирует неизвестные исходы, закрывает старого writer и ставит generation fence. Снять **финальную** revision и консистентную неизменяемую копию с нужными blobs и identity; у SQLite учесть WAL, не копировать один живой файл. Ранний dry run не заменяет финальную копию.
3. Конвертировать в непубличный каталог; сверить strict fold, refs/hashes и проекции по manifest. Проверить прерывание и drift источника. Перед publish заново сверить финальные revision/fence; разрешить admission только после публикации новой копии и поколения. Кэши пересоздаются.
4. Сохранить прежние данные и совместимый бинарник. Откат бинарника работает со старой копией; после новых записей нужен отдельный обратный перенос, а не запуск старого reader на новой копии.

[contract]: https://github.com/Proteus-harness/Proteus-core/blob/339d1582ac9b197b5c83e000545daf628b0e1bef/crates/proteus-contracts/src/contracts/session_storage.rs
[writer]: https://github.com/Proteus-harness/Proteus-core/blob/339d1582ac9b197b5c83e000545daf628b0e1bef/crates/proteus-core/src/core/session_store/remote/writer.rs
[detached]: https://github.com/Proteus-harness/Proteus-core/blob/339d1582ac9b197b5c83e000545daf628b0e1bef/crates/proteus-core/src/core/session_journal/recorder.rs#L460-L498
[swap]: https://github.com/Proteus-harness/Proteus-core/blob/339d1582ac9b197b5c83e000545daf628b0e1bef/crates/proteus-core/tests/session_storage_swap.rs
[commit]: https://github.com/Proteus-harness/Proteus-modules/blob/d6375caeeb948e7da9d495f2fe224e7d500ad25c/storage/session-storage/src/service/commits.rs
[lease]: https://github.com/Proteus-harness/Proteus-modules/blob/d6375caeeb948e7da9d495f2fe224e7d500ad25c/storage/session-storage/src/service/sessions.rs
[jsonl]: https://github.com/Proteus-harness/Proteus-modules/blob/d6375caeeb948e7da9d495f2fe224e7d500ad25c/storage/session-storage/src/backend/jsonl.rs
[sqlite]: https://github.com/Proteus-harness/Proteus-modules/blob/d6375caeeb948e7da9d495f2fe224e7d500ad25c/storage/session-storage/src/backend/sqlite.rs
[cases]: https://github.com/Proteus-harness/Proteus-modules/tree/d6375caeeb948e7da9d495f2fe224e7d500ad25c/storage/session-storage/src/tests
