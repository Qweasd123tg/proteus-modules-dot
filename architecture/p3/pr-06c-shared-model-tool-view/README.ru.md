# 06c. Одно описание инструмента, два формата запроса

OpenAI Responses и Anthropic Messages теперь используют одно внутреннее представление: ссылки на имя, описание, схему входа и полный `ToolSurface`. Оно не хранит копию спецификации и не решает, как выполнять инструмент. Публичный `ToolSpec`, его метаданные, политика и SDK остаются прежними.

Сериализаторы **не объединены**. Anthropic по-прежнему передаёт свой `input_schema`, сохраняет порядок, ставит метку кэша по прежним правилам и отказывает на неподдерживаемом типе инструмента. В Responses остались собственные типы, выбор по имени, настройки встроенных инструментов и ограничения запроса. Другие провайдеры не менялись.

Рабочий патч применяется после 06b к Modules `46ba190d83df162e5825ef1f64c4a5d38ca01e54` и даёт `103d62ebafe1566118dba61c8750b83f94afc16c`. `TEST-ONLY-anthropic-model-view.patch` добавляет только тесты. Код и тесты применяются и откатываются строго, независимо друг от друга.

## Проверка на точных исходниках

С одним и тем же закреплённым Core `63f8571997f0b1525826fe1223a58b457f1d8218` проверены сборки до и после со **строго одинаковыми тестами**: 16 для Anthropic и 19 для Responses, **35 из 35 на каждую сборку**. В том числе сравнивали JSON, порядок и кэш инструментов, выбор по имени, отказ на неподдерживаемой поверхности и компактный запрос Responses. Сетевых вызовов не было. Полный Cargo/Portable прогон и запуск живой модели не заявляю.

Для полного тестового набора возьмите после 06b обе добавки `TEST-ONLY-01-model-view.patch`, `TEST-ONLY-02-choice-and-parallel.patch` из [06b](../pr-06b-openai-tool-view/README.ru.md) в указанном порядке, затем Anthropic test-only из этой папки. Это дерево до правки `2fc3fd13a916cc909a5fab7c7a5bdd97c626ebb9`. Рабочий 06c в одной из копий даёт дерево после `cb08b94355943e6c8b09ecc7b86c92854291e7e1`.

```bash
for name in adapters::anthropic::request_tests:: adapters::anthropic::tests::request_ \
  adapters::openai::request_tests:: adapters::openai::tests::request_ \
  adapters::openai::compaction_tests::compact_encoding_preserves_controls_tools_and_history_but_removes_output_schema; do
  cargo +1.95.0 test --locked -p model-pack --lib "$name"
done
```

Сборку тестов выполняли через Rust со сверенными локальными зависимостями. Точные тесты и SHA приведены в `request-native-matrix.json`.
