# Cargo: проверить пару Core 06f + Modules 06f

06f меняет представление описания инструмента в Rust и двух его потребителей. Обе половины нужны вместе: старый Core не предоставляет новое представление. В проверенной паре 06f не добавил зависимости, возможности Cargo или обновления lock-файла.

## Подготовить и применить

Выполните [инструкцию для 06e + 06d](../../pr-06e-model-capabilities/cargo-pair/README.ru.md) в отдельной сборочной папке. Остановитесь после сравнения графа, не откатывайте 06e: ожидаются Core на 06e, Modules на 06d, согласованный сборочный Cargo.lock Modules и временное перенаправление шести путей. Ни манифест, ни lock-файл из этой папки не переносите в основной репозиторий. Нужен кэш зависимостей Cargo 1.95.0 для Linux x86-64. Переменные `W` (папка пары) и `PATCH_REPO` (репозиторий патчей) те же, что в предыдущей инструкции.

```bash
set -euo pipefail
D="$PATCH_REPO/architecture/p3/pr-06f-tool-definition"
C="$W/core"; M="$W/modules"
F="$D/06f-core-tool-definition-ref.patch"
G="$D/06f-modules-consume-tool-definition.patch"
export CARGO_TARGET_DIR="$W/target-modules" CARGO_BUILD_BUILD_DIR="$W/target-modules"
(cd "$D"; sha256sum -c SHA256SUMS)
test "$(git -C "$C" write-tree)" = de76e360a84d3ba5f73d9a539008a02c9cdceeb9
test "$(git -C "$M" write-tree)" = 1680d0ffcf30479de9b825630d52ab02dbe1e39c
meta() (cd "$M"; cargo +1.95.0 metadata --offline --locked --filter-platform x86_64-unknown-linux-gnu --format-version 1)
meta >"$W/06f-before.json"
cp "$M/Cargo.lock" "$W/06f-before.lock"
git -C "$C" apply --check --index --whitespace=error-all "$F"
git -C "$M" apply --check --index --whitespace=error-all "$G"
git -C "$C" apply --index --whitespace=error-all "$F"
git -C "$M" apply --index --whitespace=error-all "$G"
test "$(git -C "$C" write-tree)" = 837e54817286e546bbe3e9f9246d78c8970747d5
test "$(git -C "$M" write-tree)" = 4f4b462340ae91da8ae9ab8d2cb6e6757b5c474f
meta >"$W/06f-after.json"
cmp "$W/06f-before.json" "$W/06f-after.json"
cmp "$W/06f-before.lock" "$M/Cargo.lock"
python3 -B "$D/verify_source.py" "$(git -C "$C" rev-parse --absolute-git-dir)" "$(git -C "$M" rev-parse --absolute-git-dir)"
```

Сравнение делается в тех же абсолютных папках: Cargo включает путь в идентификатор локального пакета. Не сравнивайте SHA файла metadata между машинами. На стенде файлы до и после совпали байт в байт, включая активные возможности: 343 пакета в выбранном графе, 420 записей в lock-файле. В нём 365 записей из реестра, включая платформы вне выбранного Linux-графа. Прямые связи сохранились: `model-pack → proteus-contracts → proteus-model-contracts → serde`.

## Что запустить дальше

Следующие команды компилируют и запускают узкие тесты. Это **не результаты этого прогона**. Проверьте, что каждая команда выполнила **не ноль** тестов; нулевой выбор Cargo не является приёмкой. Для экономии памяти снизьте `-j 2` до `-j 1`. Ошибка из-за пустого локального реестра означает, что зависимости не подготовлены; не меняйте git-пины для её обхода.

```bash
(cd "$C"; cargo +1.95.0 test --offline --locked -j 2 -p proteus-contracts --lib model_rendering_definitions_borrow_in_order_and_leave_v14_tool_specs_intact)
(cd "$M"; cargo +1.95.0 test --offline --locked -j 2 -p model-pack --lib adapters::openai::request_tests::)
(cd "$M"; cargo +1.95.0 test --offline --locked -j 2 -p model-pack --lib adapters::anthropic::request_tests::)
```

Проверки запросов дополняют, но не заменяют сравнение фактического JSON-трафика с одинаковыми входами до/после. Для возврата к 06e + 06d на **этой** паре:

```bash
git -C "$M" apply -R --check --index "$G"; git -C "$M" apply -R --index "$G"
git -C "$C" apply -R --check --index "$F"; git -C "$C" apply -R --index "$F"
cmp "$W/06f-before.lock" "$M/Cargo.lock"
```
