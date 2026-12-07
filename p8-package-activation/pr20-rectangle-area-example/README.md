# Внешний Rust-модуль: площадь прямоугольника

`rectangle_area` принимает две целые длины от 1 до 10 000 мм и возвращает
`{"area_mm2":21}` для сторон 3 и 7. Это обычный инструмент `tool/v7`
на неизменённом публичном process SDK Proteus. Нет модели, чата, диска,
сети, внешних команд или host callbacks. `ReadOnly` описывает инструмент
для политики Core; эта метка не является песочницей.

## Сборка

Папка является отдельным Cargo workspace. Нужен Rust 1.95.0; в
`Cargo.toml` закреплён публичный Core/SDK `5e41a387e676c2bdc5b0b2e457bc8c4e504ae33b`.
До первого запуска закрепите разрешение зависимостей через
`cargo generate-lockfile`; дальше используйте `cargo build --locked`.
При воспроизведении из локального зеркала SDK проверьте тот же commit и не
заменяйте его произвольным checkout или бинарником похожей версии.

Core той же ревизии предоставляет отдельный host-side validator:

```bash
cargo build --locked --manifest-path /exact/Proteus-core/Cargo.toml \
  -p proteus-module-protocol --features conformance-cli --bin proteus-component-conformance
```

## Проверка настоящего процесса

```bash
cargo build --locked
python3 -B package_check.py stage --worker target/debug/proteus-rectangle-area --package ./geometry-package
python3 -B package_check.py verify --package ./geometry-package \
  --conformance /exact/Proteus-core/target/debug/proteus-component-conformance
```

`stage` создаёт отдельную папку автора и записывает стандартный `module.json`
с SHA-256 готового executable. `verify` сверяет метаданные и байты до запуска,
после чего публичный conformance CLI запускает отдельно нативный worker:
handshake wire v3, list, три допустимых вызова, четыре отказа JSON Schema.
Не нужны release, Desktop, запуск агента или модель. Это не универсальный
валидатор чужих пакетов; форма здесь строго ограничена этим примером.

## Включение вручную

В отдельном рабочем профиле используйте уже существующую композицию
модели/цикла/контекста, добавьте `rectangle_area` в `tools.enabled`, затем:

```toml
[components.rectangle-area]
command = "/absolute/geometry-package/bin/proteus-rectangle-area"

[components.rectangle-area.exports.tool."example.geometry"]
```

Это **явное подключение в конфиге**, а не установка. Не добавляйте отдельный
раздел `[tools]`, если он уже есть. При подключении штатным путём Desktop
каталог сначала проверяет распакованный `module.json`, executable и SHA-256;
затем существующий Core API `POST /config/builder` регистрирует абсолютную
команду и exports через `component_packages`. Этот пример не заменяет
Desktop installer, не выбирает инструмент за пользователя и не выдаёт
разрешения. Полный цикл install/update/remove, UI-only вариант и readable
fallback после удаления требуют отдельной проверки.

## Что закрывает карточку PR-20 частично

По сравнению со штатным standalone `examples/modules/rust-tool` добавлены
прикладной ввод с конечной числовой схемой, сборка стандартного package
manifest и проверка точного executable по SHA перед реальным протоколом.
Вычисление остаётся в модуле; Core владеет активацией и политикой, SDK только
контрактом и обработкой wire. Некорректные аргументы отклоняются на SDK-границе,
короткая операция без состояния не создаёт своего потока, отмены или журнала.
Публикация результата идёт через стандартный текстовый `ToolResult`.

Это **не** новый вертикальный `geometry` contract, application operation, process
projector или renderer из плана. Не проверены пять extension-сценариев PR-13,
основанный на них общий corpus для Rust/JS/Python и полная приёмка внешним
автором. Не нужно добавлять общую регистрацию произвольных методов или
подменять недостающие стадии нового контракта старым tool.

## Что уже прогнано

- Физический отдельный worker из исходников этого примера: handshake/list,
  три корректных вызова (включая границу) и четыре отклонения схемы. Worker
  SHA-256 `79af835ab625ec2e38c7520151a9f23f7df0b12f0f4c79caa1af1cf4eef1f6d5`,
  host validator `0a2378bf69a816ed181b0e3d6257e4e891f07074a770990b8f2c5b041bd0acd2`.
  Собрано Rust 1.95.0 из закреплённого SDK/исходников с уже собранными
  зависимостями; отдельная чистая сборка по Cargo.lock не доказывалась.
- Отдельно реальный Core по loopback с авторизацией принял готовый пакет
  через штатный `/config/builder`. После перезапуска зарегистрированная
  команда и экспорт остались. Инструмент не включился сам; история,
  модель и разрешения не изменились. CLI Core
  `4eef6119573545e9253c6e61b7c9a0a7d85037bf56cd43a4c01814a8d6c6ac75`.

Тест полезен как стартовый образец SDK. Вызов инструмента **из**
Core после установки, UI-рендерер и обновление/удаление не приняты этой проверкой.

Два отрицательных запуска регистрации (повтор ID и wildcard вместо
конкретного экспорта) получили HTTP 400 без записи в профиль или журнал.
Пример запуска: `python3 -B registration_check.py --package geometry-package
--core CORE_CLI --core-source CORE_SOURCE --reference REFERENCE_MODULE
--storage STORAGE_MODULE`.

Дополнительный [нативный прогон](invocation-proof/README.md): обычный `/send`
через Core делает один реальный вызов установленного пакета после явного
включения инструмента. До включения модель не видит его в списке. Это
не проверка графического установщика, обновления или удаления пакета.
