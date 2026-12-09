# Proteus Modules: совместимость девяти готовых патчей перед интеграцией

База Modules: [`34051698018278e1601defaf248d81fecbdf92c1`](https://github.com/Proteus-harness/Proteus-modules/commit/34051698018278e1601defaf248d81fecbdf92c1). Источник патчей Dot: [`360479fb6a6d87b5af94aff010d2c258fd39b4cd`](https://github.com/Qweasd123tg/proteus-modules-dot/blob/360479fb6a6d87b5af94aff010d2c258fd39b4cd/coupling/README.md).

**9/9 применились строго и 9/9 снялись обратным применением.** Порядок: #0136 → #0140 → #0145 → #0151 → #0156 → #0166 → #0177 → #0183 → #0188. Изменяются 13 разных файлов, пересечений путей и конфликтов между этими девятью нет. Режим каждого файла до и после `100644`.

Исходные 13 blobs и 9 файлов патчей сверены с точными GitHub Git trees (`d7906c08df16ad3be3f02d09f8f0e1d9e9b42e0f`, `d41280890c0a71807a697ebf336bc3ce59489cef`), включая размер и режим. Локальная копия ограничена этими путями. Проверка: обычный `git apply --index` и `--check` с `--whitespace=error-all`, без `--3way`, игнорирования пробелов или правки патчей. После снятия индекс, режимы, дерево и байты вернулись к началу. Репозитории и ветки не изменены.

## Один слой на старой базе

У **#0145** в строке `index` указан blob без #0082: `1a14344d4ffeae46289eda78b7c1da67a5a7dc7c`. Точный текущий blob `fdf9594c8096a5f6423ac8af8143a64c33f92e76` уже включает #0082 и принимает #0145 обычным строгим применением. #0082 заново не нужен. На старом blob строгий порядок #0082 → #0145 работает и полностью снимается в обратном порядке. Обратный порядок наложения #0145 → #0082 на старой базе **не проходит**: второй hunk #0082 ожидает прежний текст подсказки. На текущей базе #0082 уже есть, так что это не конфликт между девятью патчами. В журнале Git только у #0145 есть ожидаемое смещение на одну строку: −1 при наложении, +1 при снятии; контекст не ослаблялся.

В остальных 12 путях результирующие blobs совпали с полным postimage SHA самих патчей. SHA итоговых blobs далее можно использовать для проверки своей интеграции. Это проверка Git-совместимости, не сборка и не проверка рантайма: тесты, модель, провайдеры и продуктовые инструменты не запускались.

| Патч | Файл | Git blob после применения |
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

Дерево локальной выборки из 13 путей до/после снятия: `d024a2d0d8a2a69d24788f01fc2249ab35c1fe04`; после наложения: `e861a5d6171144bbb5f3cfd8830cdd08b8829759`. Это не SHA полного репозитория.
