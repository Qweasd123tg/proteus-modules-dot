# Прогон зарегистрированного инструмента через обычный Core

После staging и conformance-проверки из корня примера:

```sh
python3 -B invocation-proof/check.py --package ./geometry-package \
  --core /absolute/proteus --core-source /exact/Proteus-core \
  --reference /absolute/proteus-reference-module \
  --storage /absolute/proteus-session-storage-module
```

Нужен Python 3.12+ и уже собранные локальные бинарники. Не нужны сеть, сборка,
реальная модель, GPU, Desktop или специальный endpoint инструментов. Core
слушает 127.0.0.1 на случайном порту с одноразовым токеном. Профиль и история
одноразовые. Используется SHA-проверенный публичный `examples/modules/component_runtime.py`
из исходников Core `5e41a387e676c2bdc5b0b2e457bc8c4e504ae33b`.

Порядок: обычный seed → регистрация пакета через /config/builder → контроль
выключенного инструмента → явный выбор `tools_enabled` → обычный /send →
проверка ToolCall/ToolResult в истории → выход и холодное открытие той же
сессии. Доступы не повышаются, политика `ask_write`, режим `normal`. Для
воспроизводимости фиктивная модель принимает только три объявленные фразы и
не умеет вызывать другие инструменты. Это не тест установки через Desktop.
