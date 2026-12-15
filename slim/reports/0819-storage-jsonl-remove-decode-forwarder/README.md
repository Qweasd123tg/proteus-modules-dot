# ARCH172 — один обычный вход в JSONL-декодер

codec::decode был проходной функцией: делал только вызов decode_with_witness с None. Теперь обычный читатель страниц, display tail, fallback после reauthentication и запрос свидетельства используют один приватный decode с явным None/Some. Отдельный decode_replaying с cache и origins остаётся. Не меняются ни проверка хеша, ни границы, ни владельцы, ни выделения и освобождение рабочего состояния (включая свежий upstream release allocation). +7/−13 продуктовых строк, +6/−6 адаптация существующих тестов. Нет утверждения, что этот проходной вызов не инлайнился или что удаление измеримо ускоряет приложение.

| База | Вариант (один) | Git tree до → после |
|---|---|---|
| Чистые Modules f5ac48a1ead6cc7e316a0a8af64f5d9044b41860 | candidate.patch | ad0bb0adfe25818db4d2ce3a698869889de3d700 → ff080e5c992880c0df0dc1050005fc968b6f63bf |
| Те же Modules + 64 Storage-предшественника через #0813-after-0807 из Dot fc067421ef723914f148fed53547196312bc2560 (#0816) | combined.patch | 3c1efcfba36fde64137ead70fb764fe4a610cc71 → 117bc1f52b2aa44d4df35a2f78623fb6c3d3a92b |
| Свежие Modules ab511712b807cbcaf02b171f2c88e7f1fa099ab3, без стека | тот же combined.patch | 11d6db9db6fc6f40210194acf25e5764391cb2c5 → 7632a6f8a2b5d8de36ce9a597cacf15025bca57e |

SHA-256 candidate.patch 967505bd05df0be50f537d725e2cde993ccfc06435189409fa9f251cafe4438b; combined.patch abbc3857c44161edc02fc79ee5e4c5c89774f72ca60fe4cc8d1d5925d01e0ee2. Все apply/reverse точные, включая обратный порядок 65 Storage-патчей. Все 64 входа сверены побайтно с Dot. Rustfmt и whitespace без замечаний. Cargo.lock и Core 4ea55a2ad91b7cdcf9e20d94cf11119c14cf5803 прежние.

**Нативные проверки.** 4/4 в шести деревьях (24 выполнения): обычный tail и точный cache hit, старые и новые форматы hook inline/packed, singleton с выдачей свидетеля и чтение после повторной проверки внешних chunks, deferred page. Перед каждым вариантом отдельно пересобраны record-store и session-storage; журнал компиляции сохраняет их фактические пути. Первый диагностический компиляционный отказ из-за оставшегося test call не входит в матрицу; он исправлен до фиксации этих хешей.

**Процессный JSONL через stdio.** На точных архивной и свежей базах локально слинкованы без модификации fixture source files journal_fixture.rs и test_storage.rs через rustc из соответствующих свежих артефактов session-storage/record-store и закреплённого SDK. Не собирал весь reference-module и не называю этот физический fixture поставляемым Conversation-воркером. Проверка: 8 пар на каждую базу (16 пар / 256 ответов, 16 ожидаемых отказов после освобождения handle). Режимы 48 / 319 489 байт текста, точный захват JSONL inline / external shared chunks, commit и повтор, перезапуск, ReadRecords повторно, ReadConversation, ReadDisplayTail и CommitStatus. SHA фактического журнала и внешних blobs/chunks не изменился после холодных чтений; включён в A/B-корпус. Обе пары нормализованных transcript дают SHA-256 c6ef402238bdb9f03e037b4f3dd4d4027c9be2d99177e76caa46e1b24de7f107.

Ограничения: это targeted native и stdio JSONL, не полный suite, HTTP, Desktop, Portable или бенчмарк. Никаких записей в исходные репозитории или Dot.
