# Proteus: описание Cargo-пакета → индекс Modules → читатель Desktop

Dot `4005aeff5aee7f339fc0e3d2977c08fade25965b`. Modules `6b19a3db78afaacb778c90e023cb818f0a28f121`, Desktop `aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366`. Патчи #0098 и #0103 наложены в этом порядке на изолированную копию. Проверены Git blob SHA‑1 45 входных файлов Modules, обоих патчей и исходника читателя.

## Генерация
1. После патчей исходный, зафиксированный индекс прошёл `scripts/catalog.py --check`, код 0.
2. Изменили только `[package].description` в `components/context-pack-module/Cargo.toml`. Старый индекс отвергнут (код 1, «Каталог устарел») и не изменился.
3. `--write` вернул 0, следующий `--check` вернул 0. JSON отличается только полем `entries[4].description` в `context-pack`; остальная запись и 19 других записей совпали. Список Exports сохранился.

## Читатель
Собран полный неизменённый `src/catalog/schema.rs` (Git blob `e5ba31e67196bb59d403931c6f1b1acf2c69ee1a`) и вызван `schema::read` для старого и нового индекса. Компилятор `rustc 1.100.1 (20ddd0171 2026-11-25)`; офлайн-кэш anyhow 1.0.102, serde 1.0.228, serde_json 1.0.151. Версии библиотек отличаются от полного Cargo.lock Desktop. Заглушки только для (неиспользованных) `skills::read` и `skills::body`: при вызове паникуют. JSON загружал настоящий Rust-читатель, не заглушка.

**20 строк в каждом индексе, 0 ошибок.** После выравнивания одного поля модели совпали по всем полям, включая категорию, имя, версию, пути, команду и требования сборки. Корневые папки сравнивались отдельно с ожидаемыми временными путями.

- Было: Построение контекста задачи и рабочей области. Exports: context/codex_context, context/repo_aware, context/simple.
- Стало: Сводка автора: "каталог" · проверка UTF‑8. Exports: context/codex_context, context/repo_aware, context/simple.

Desktop передаёт это поле в карточку напрямую: `.child(div().text_sm().child(entry.description.clone()))` ([точная строка 199](https://github.com/Proteus-harness/Proteus-desktop/blob/aab8b2fb20d961ccbf0bfcbcedccbe44c9ec1366/src/ui/settings/catalog/details.rs#L199)). GPUI и отображение окна не проверяли.

Без полной сборки Desktop, установки, auth, сети, запуска модулей и выполнения argv из каталога.
