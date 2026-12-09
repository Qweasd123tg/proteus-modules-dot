# Proteus Modules: контрольная сверка на рубеже 200 ready-файлов

База Modules: [`34051698018278e1601defaf248d81fecbdf92c1`](https://github.com/Proteus-harness/Proteus-modules/commit/34051698018278e1601defaf248d81fecbdf92c1). Пакет Dot: [`212d3c44fc0a2aa4404bb2431acaefdbc83176bf`](https://github.com/Qweasd123tg/proteus-modules-dot/blob/212d3c44fc0a2aa4404bb2431acaefdbc83176bf/coupling/README.md).

В закреплённом дереве Dot **202 ready-патча во всех репозиториях, из них 35 относятся к Modules**. Сверка 28 старых патчей сохраняется: байты самих патчей те же, 22 уже были внесены в эту базу, #0004 остаётся историческим пересечением. К интеграции остаются **12**, не 14: девять со сверки Wave36 и #0191, #0195, #0201.

**12/12 применились и 12/12 снялись в обратном порядке** на 15 точных файлах. Порядок наложения: #0136 → #0140 → #0145 → #0151 → #0156 → #0166 → #0177 → #0183 → #0188 → #0191 → #0195 → #0201.

## Пересечения и зависимости

- **#0145:** прежний preimage не включает #0082; он уже в базе. Git использовал тот же контекст со смещением в одну строку. На старой базе порядок #0082 → #0145 обязателен: в Wave36 обратный порядок строго не прошёл.
- **#0191 и #0145:** затрагивают один файл формы Tool Selection, но разные блоки. Изолированная проверка обоих порядков на `34051698` дала одно итоговое дерево и вернула стартовые байты после снятия. В основном стеке у #0191 уже составной входной blob, это не конфликт.
- Остальные пути не пересекаются. Для 14 из 16 записей о файлах после отдельного шага совпал полный postimage из патча; две составные записи относятся к указанным выше #0145 и #0191.

## Проверка и результат

Хеши и режимы взяты из официальных Git trees Modules `d7906c08df16ad3be3f02d09f8f0e1d9e9b42e0f` и Dot `4e4712b683fbbcd9de04959317da31ec394fceb1`. Все 15 входных source blobs, 12 файлов патчей и режимы `100644` сверены в отдельной копии. Использовано прямое `git apply --index --check` + `git apply --index`, затем то же с `-R`, с `--whitespace=error-all`, без `--3way`, игнорирования пробелов или правки патчей. Поэтапное снятие восстановило каждое предыдущее дерево, итоговое снятие восстановило все режимы и байты; рабочая копия снова чистая. Это проверка Git-совместимости, не подтверждение сборки, тестов или работы приложения.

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

Дерево локальной выборки до и после снятия: `6e3d35b9fed2b326792be064129e2e6ec18221f4`; после наложения: `1f216ea348c423cdd121e48818361ba67e31cf26`. Это не SHA полного репозитория.
