# Пример читателя результата без Core и SDK

В 06a типы `ToolResult` и `ToolContent` вынесены из общего Contracts. Этот отдельный пример читает только тело ответа. В проверенной нативной сборке он линкуется с `proteus-content-types` и `serde_json`; в доступном ему списке файлов нет Core, `proteus-contracts`, `proteus-kernel` или SDK. Нейтральный `proteus-kernel-contracts` остаётся зависимостью для идентификатора вызова. Это доказательство независимого читателя, не замер размера или памяти приложения.

Проверки на Linux (Rust 1.95):

1. Успешный синтетический ответ v7: Text, JSON, Image, Binary в исходном порядке. Хеш канонических данных после чтения и записи совпал с [сигнатурой 06a](../pr-06a-content-types/native-matrix.json).
2. Предметный отказ: результат с `ok: false` вернулся в том же формате, без подмены ошибкой разбора.
3. Неизвестный тип содержимого: ошибка разбора, без частичного результата.

Первые два входа взяты из реального локального прохода 06a. Все входы синтетические. `native-witness.json` и `link-closure.json` фиксируют выполненную нативную линковку и результаты. Полную сборку этого примера через Cargo не запускали.

Для самостоятельной сборки разместите `src` и `inputs` в новом каталоге, подставьте путь к подготовленному Core 06a `5a379cca4edc236a2994a8ce2c8294b00237d513` вместо `@CORE@` в копии `Cargo.toml.in` под именем `Cargo.toml`. Временный каталог примера не должен быть внутри дерева Core. После сборки можно прогнать:

```bash
BIN=target/debug/proteus-content-only-witness
"$BIN" accepted < inputs/accepted.json > accepted.output
"$BIN" refused < inputs/refused.json > refused.output
if "$BIN" accepted < inputs/unknown_variant.json > unknown.output; then exit 1; fi
test ! -s unknown.output
```

Полную совместимость внешнего SDK проверяет отдельный [06a](../pr-06a-content-types/README.ru.md); этот пример не отправляет вызовы инструментов.
