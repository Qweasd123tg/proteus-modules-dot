# Desktop: один прогон тестов, два разных сценария в окне

[Desktop `f4c129e9fefeb143a3ff568445f532fd6d0ec19b`](https://github.com/Proteus-harness/Proteus-desktop/tree/f4c129e9fefeb143a3ff568445f532fd6d0ec19b), [Dot `d4f219f80a925c53f14881107ba6f57dc426eb19`](https://github.com/Qweasd123tg/proteus-modules-dot/tree/d4f219f80a925c53f14881107ba6f57dc426eb19/coupling). Речь о двух **существующих кандидатах**: [меню модели Codex](wave94-desktop-codex-model-menu.md) и [проверка текста для вложений](wave95-desktop-borrowed-clipboard-routing.md). Нового патча нет.

## Совместимость и сборка

Оба точных патча из Dot строго применились к четырём исходным файлам в обоих порядках и дали одно проверочное дерево `e8d0e45f0084debe45647182b05a5b880fb3e9d1`; обратное применение вернуло `b0ed457e45f00d7998c9776c332fd343792cc4bc`. Это деревья четырёх файлов, не всего Desktop. Других готовых патчей и кандидатов на эти пути в указанном Dot не найдено.

У всех четырёх сценариев один тестовый бинарник `proteus-native`. Достаточно одной сборки исходной версии и одной сборки с обоими кандидатами:

```sh
cargo +1.100.1 test --locked --offline -p proteus-native --bin proteus-native --no-run
```

В сохранившемся тестовом бинарнике запускать `--exact` с именами ниже и проверять, что каждый вызов выполнил **один** тест, не ноль. Первые три теста есть в исходной версии, четвёртый добавляет кандидат.

- `ui::chat::codex::controls::tests::explicit_model_and_catalog_default_choose_the_first_matching_row`
- `conversations::tests::removed_models_are_not_sent_and_unsupported_effort_uses_model_default`
- `conversations::tests::explicit_codex_selection_survives_restart_for_current_and_new_threads`
- `ui::chat::attachments::tests::clipboard_attachment_routing_matches_editor_text`

Это обычные Rust-тесты без открытия окна; сборка пакета всё равно требует закреплённого `proteus-contracts` Core `d02b36f3b468cf8e90e38e2b1eb7b6d25f6ad74c` и графических библиотек для линковки. Если Zig/Ghostty блокирует только штатные возможности, тот же ограниченный прогон можно явно собрать с `--no-default-features`, одинаково для обеих версий; это **не** проверка штатной сборки. План и наложение проверены, Cargo и окно в этом проходе не запускались.

## Как не перепутать два сценария в окне

**Модель Codex.** Запускать `--agent codex` с `PROTEUS_CODEX_EXECUTABLE`, указывающим на изолированную копию [`examples/codex/mock-app-server.py`](https://github.com/Proteus-harness/Proteus-desktop/tree/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/examples/codex), в отдельном тестовом графическом сеансе с изолированными HOME, XDG_CONFIG_HOME, XDG_DATA_HOME и XDG_CACHE_HOME и `PROTEUS_CODEX_FIXTURE_STATE` внутри стенда. В обычной заглушке одна модель: в копии добавить вторую с отличными `id` и `model`, у которой `defaultReasoningEffort` отсутствует среди `supportedReasoningEfforts`. Проверить обе подписи и отметку выбора, затем синтетический ход и перезапуск. Для проверки по протоколу записать только поля `params.model` и `params.effort` запроса `turn/start` (для второй модели ожидается её `model` и `null`). Стандартный RPC-журнал не пишет эти поля. Никакого реального Codex или обращения к модели.

**Вставка вложений.** Открыть обычный чат Proteus через [`examples/performance/chat-spaces/run.py`](https://github.com/Proteus-harness/Proteus-desktop/tree/f4c129e9fefeb143a3ff568445f532fd6d0ec19b/examples/performance/chat-spaces) с `--native`, абсолютным путём к бинарнику и новым каталогом стенда. В Codex этот путь отключён: `attach_clipboard` проверяет `supports_core()`. Вставить раздельно синтетический текст и одно изображение, проверить редактор/миниатюру, сообщение **не отправлять**. Смесь `String`, `Image` и `ExternalPaths` проверяет тест с конкретными `ClipboardEntry`: Wayland для внешнего источника выбирает текст либо изображение, а не объединяет типы, так что объявление двух MIME-типов не является проверкой смешанного `ClipboardItem`. В режиме Wayland обе стадии дополнительно могут брать копию из уже заполненного кэша платформы. Патч убирает повторную склейку текста в обработчике вложений, а не вызовы чтения буфера или копии в платформенном кэше.
