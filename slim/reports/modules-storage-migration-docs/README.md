# ARCH28. Какая часть хранилища умеет переносить старые журналы

Самостоятельный патч к [Modules a7728b7a](https://github.com/Proteus-harness/Proteus-modules/commit/a7728b7aae8f569a241da85e01edeec5c035503c). Только `storage/session-storage/README.md` и подпись входящей ссылки в корневом `README.md`: +32/−18. Реализация и возможности программы не менялись.

В README библиотеки оставалась инструкция для уже удалённого интерфейса. Её прежняя ссылка вела в несуществующий раздел справки. Теперь [инструкция по подготовке и откату](https://github.com/Proteus-harness/Proteus-modules/blob/d915af0c486db91d1756ec3ba151f4299fbfe7ae/components/session-storage-module/README.md#подготовка-переезда) привязана к предыдущей ревизии, а не к действующей поставке. Номер версии `0.1.0-alpha.3` сам по себе эти сборки не отличает.

- [Штатный процесс](https://github.com/Proteus-harness/Proteus-modules/blob/a7728b7aae8f569a241da85e01edeec5c035503c/components/session-storage-module/src/main.rs#L102-L120) принимает для чатов только `conversation`. В обычном запуске из флагов доступен только `--version`. Старый физический журнал без владельца Conversation не открывается как новый чат и не конвертируется при смене профиля.
- На Unix с `private-conversation` [библиотека](https://github.com/Proteus-harness/Proteus-modules/blob/a7728b7aae8f569a241da85e01edeec5c035503c/storage/session-storage/src/lib.rs#L20-L25) сохраняет API подготовки, проверки, активации и отката. Оба физических журнала остаются в библиотеке и в тестовом процессе. Это не дополнительные экспорты штатного пакета.
- [Журнал операций вне чата](https://github.com/Proteus-harness/Proteus-core/blob/469b7e632b8c28f3151e50ee3928b2a48dfa3ae3/crates/proteus-core/src/standalone_operations.rs#L282-L306) по-прежнему выбирает JSONL или SQLite. [Опубликованный отчёт](https://github.com/Proteus-harness/Proteus-core/blob/469b7e632b8c28f3151e50ee3928b2a48dfa3ae3/crates/proteus-core/src/standalone_operations/reports/artifact.rs#L22-L77) — отдельный проверяемый JSON-снимок Core.

Проверены все пять ссылок в README библиотеки и входящая ссылка из корня. Сверены заголовки старой инструкции, объявление пакета, каталог, исходники и тест на отказ от пяти прежних команд. Тесты изучены по коду, не запускались. Сборок и действий с историями не было.

На чистом индексе `git apply --check --index`, применение, обратное применение, `git am` и `git diff --check` прошли. Обе формы патча дали дерево `719380de3958ea1d506804f7225bfb194c1690e4`, откат вернул `25c49f7ce67c214b0ad2b90738621e3b9faec6d7`.
