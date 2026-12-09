# Proteus Modules: сверка пачки на 235 ready-файлах

База Modules: [`34051698018278e1601defaf248d81fecbdf92c1`](https://github.com/Proteus-harness/Proteus-modules/commit/34051698018278e1601defaf248d81fecbdf92c1). Закреплённый пакет Dot: [`8f85afe2863826f89f6363b2b2410dfcf7824435`](https://github.com/Qweasd123tg/proteus-modules-dot/blob/8f85afe2863826f89f6363b2b2410dfcf7824435/coupling/README.md).

С предыдущей сверки Wave41 количество ready-файлов выросло с 202 до 235. Все прежние 202 файла сохранили blob и режим. Из 33 добавленных файлов (#0207–#0239) семь относятся к Modules: #0210, #0214, #0217, #0223, #0228, #0234, #0239. Итого в каталоге 42 относящихся к Modules ready-файла: 22 уже учтены в базе, #0004 остаётся историческим пересечением, **19 ожидают наложения**.

**19 из 19 наложились и 19 из 19 снялись** в обратном порядке. Проверены 22 точных исходных файла и 26 изменений файлов по шагам. После каждого снятия получено дерево предыдущего шага. Голова локальной выборки, входные байты и режимы полностью восстановлены, рабочая копия чистая.

Порядок: #0136 → #0140 → #0145 → #0151 → #0156 → #0166 → #0177 → #0183 → #0188 → #0191 → #0195 → #0201 → #0210 → #0214 → #0217 → #0223 → #0228 → #0234 → #0239.

## Пересечения

- **Context Pack: #0183 обязательно до #0223.** В этом порядке оба фрагмента #0223 применились, со смещениями на +4 и +34 строки. Обратный порядок строго не проходит: #0183 всё ещё ожидает прежний заголовок соседнего цикла. После снятия в обратном порядке исходники восстановлены.
- **Схема моделей: #0214 и #0239 независимы по порядку.** Они затрагивают два общих файла — схему и её тесты, но разные поля и тестовые блоки. Оба порядка дали одинаковое дерево. При #0214 → #0239 фрагмент тестов #0239 смещён на +28 строк.
- **Tool Selection: #0145 и #0191 независимы на этой базе.** Оба порядка дали одинаковое дерево. #0145 сдвинут на −1 строку, потому что #0082 уже в базе. На прежней базе нужен последовательный порядок #0082 → #0145.
- Других общих путей в ожидающей пачке нет. Из 26 записей о файлах 21 совпала полным postimage, ещё пять составные: #0145, #0191, #0223 и два файла #0239.

## Метод

Закреплённые Git trees: Modules `d7906c08df16ad3be3f02d09f8f0e1d9e9b42e0f`, Dot `d8daf55d07eda44def03eda933a8053a65cd4dd7`. Для каждого входного файла и файла патча сверены размер, blob и режим `100644`. Использованы `git apply --index --check` и `git apply --index`, затем то же с `-R`; правило `--whitespace=error-all`, без исправлений патчей или `--3way`.

Дерево локальной выборки до и после снятия: `e687c306db5373f5ca860c23a043ee4720a2db98`. После наложения: `0dc406384a376d50a8588ee10b68d3f135fba6da`. Это не SHA полного репозитория. Сборки, провайдеры и реальные пользовательские данные не задействованы.

| Шаг | Файл | Blob сразу после шага |
|---|---|---|
| #0136 | `tool/skill-pack/src/discovery.rs` | `bb2e63092d5730676ac27f1a78eb87a3a142752a` |
| #0140 | `hook/hook-pack/src/config_schema.rs` | `1f206952c7f3a22be6ecf96457b57c1eb65a9fbf` |
| #0145 | `hook/tool-selection-hook/src/config_schema.rs` | `38175437cf91791b418fde6f8c850c10d31233e1` |
| #0151 | `tool/git-tools/src/lib.rs` | `4d16aef9f0356e93e2bed031809a2f417451d88d` |
| #0156 | `tool/code-mode/src/config.rs` | `745516cdc39e137d20c36fbc7ed7d81d6a9e2e46` |
| #0166 | `model/opencode-provider/catalog-presentation.mjs` | `8bfd0a6e4ba344db6f58cc94ad4a2fbf74452d5f` |
| #0166 | `model/opencode-provider/tests/catalog-presentation.test.mjs` | `17fd458c0ba7664b71552c9b87633b36f3d61c09` |
| #0177 | `model/model-pack/src/adapters/mod.rs` | `c81727b7d12d5d9bf21bda5c23affd95a55831d7` |
| #0177 | `model/model-pack/src/adapters/openai/codex_catalog.rs` | `d26860b4f7541bf3e014c682be57dc642412f9c4` |
| #0177 | `model/model-pack/src/adapters/openai/go/catalog.rs` | `47bf98eed7c16a42b26c7472fe497e1a098c54a4` |
| #0183 | `context/context-pack/src/config_schema.rs` | `518933e5cdc64944004983c9be2209e2b14ba424` |
| #0188 | `context/context-pack/src/codex.rs` | `5ff90005690b65b4472fbe100a8b62b88ee18a84` |
| #0188 | `context/context-pack/src/lib.rs` | `6814c9c38d0f91b612107a5a80c0725569813e60` |
| #0191 | `hook/tool-selection-hook/src/config_schema.rs` | `60f4ba27c8000a1ccd1eeaf49cdadb4eae2804e4` |
| #0195 | `model/model-pack/src/fake.rs` | `c466711b6851fe23a5877ef872bcc91a3bbaa030` |
| #0201 | `context_provider/memory-adapter/src/tools.rs` | `568ef4a13a894c3673a232dcf5e623e26da05c8a` |
| #0210 | `tool/file-tools/src/read_many.rs` | `dfbfd7e1f85f7397ebca750b1f92e1b9604565f4` |
| #0214 | `model/model-pack/src/adapters/config_schema.rs` | `4db1f4a4f8e8d5a60bfddee8b2615f04aa399acb` |
| #0214 | `model/model-pack/src/adapters/config_schema/tests.rs` | `da9ddb0c48f7635c43a05fdde41290ae4e33f570` |
| #0217 | `context_provider/rg-search/src/tool.rs` | `52bccda8fa2e9bd4ce278a493a8eac97a55db7b6` |
| #0223 | `context/context-pack/src/config_schema.rs` | `c73f42309a1b409842c530d413c9f01c73e414e1` |
| #0228 | `context_provider/memory-pack/src/lib.rs` | `f8c2e925829923d7073b1ec4f9358f7e6d247470` |
| #0234 | `context_provider/sqlite-memory/src/lib.rs` | `2fdc9ba4a362621d623d3a770675eddd638d617a` |
| #0234 | `context_provider/sqlite-memory/src/tests/recall.rs` | `ba2ce93fa2512b4d9f05b00a1832e5ee18fdfd14` |
| #0239 | `model/model-pack/src/adapters/config_schema.rs` | `5ef79870425090e1c156bb2b334b0efd3b5ae86a` |
| #0239 | `model/model-pack/src/adapters/config_schema/tests.rs` | `d4f569ff3b03b2de6c50a45665d99860f74c5680` |
