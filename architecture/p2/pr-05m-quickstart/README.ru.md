# Проверка Proteus 05m без чата

Проверяйте на Linux, в отдельной копии репозиториев и на новых временных данных. Это лабораторный запуск, не переключение установленного Desktop или обычных чатов. Для чистой сборки нужны Git, Bash, Python 3.11+, Rust 1.95.0 и штатные нативные зависимости Proteus.

## 1. Подготовить точные исходники

Выполните только первый раздел [инструкции 05f](../pr-05f-quickstart/README.ru.md), остановитесь **до перенаправления Cargo**. В `$W/core` должен быть staged tree `3275258e8e061b4217f98dfbb28e4c2e8188773f`, в `$W/modules` — `6cf48a4b350cc1eb0f31abb48cb6002f319685bb`.

В отдельном checkout репозитория патчей (`$PATCH_REPO`) откройте эту версию инструкции. Она не использует рабочую ветку `main` Core или Modules. Следующая команда сначала проверяет все семь продуктовых патчей и обратное применение в отдельных индексах, затем обновляет только две указанные временные копии. Без `--apply` она выполняет только проверку.

```bash
S="$PATCH_REPO/architecture/p2/pr-05m-quickstart"
(cd "$S"; sha256sum -c SHA256SUMS)
python3 -B "$S/advance_05m.py" --core "$W/core" --modules "$W/modules" \
  --patch-root "$PATCH_REPO" --scratch "$W" --apply
test "$(git -C "$W/core" write-tree)" = 9625403345a8c47dd06a4f62945102ddbae35401
test "$(git -C "$W/modules" write-tree)" = 577802b1cde365cfd66a755b64bc67ef6e8ba1e3
```

## 2. Собрать согласованную пару

После применения патчей перенаправьте только локальные пути между двумя временными копиями. `$W/prepare_cargo_05e.py` уже сохранён из первого раздела 05f. В скрипте меняются только метки проверяемых деревьев.

```bash
printf '%s  %s\n' 112a21d284bc640568f1da68df745434869f81ba9d78c30059d90422980a6735 "$W/prepare_cargo_05e.py" | sha256sum -c -
sed -e 's/^DOT_SNAPSHOT = ".*"/DOT_SNAPSHOT = "5a46b69998968bbc067096341781dadf3c93b670"/' \
    -e 's/^CORE_TREE = ".*"/CORE_TREE = "9625403345a8c47dd06a4f62945102ddbae35401"/' \
    -e 's/^MODULES_TREE = ".*"/MODULES_TREE = "577802b1cde365cfd66a755b64bc67ef6e8ba1e3"/' \
    "$W/prepare_cargo_05e.py" > "$W/prepare_cargo_05m.py"
python3 -B "$W/prepare_cargo_05m.py" --scratch "$W" --apply
(
  cd "$W/modules"
  export CARGO_TARGET_DIR="$W/target-modules" CARGO_BUILD_BUILD_DIR="$W/target-modules"
  cargo +1.95.0 metadata --format-version 1 \
    --features proteus-session-storage-module/private-record-store > "$W/modules-metadata.json"
  python3 -B "$W/prepare_cargo_05m.py" --scratch "$W" --verify-metadata "$W/modules-metadata.json"
  cargo +1.95.0 build --locked -p proteus-session-storage-module --features private-record-store
)
(
  cd "$W/core"
  export CARGO_TARGET_DIR="$W/target-core" CARGO_BUILD_BUILD_DIR="$W/target-core"
  cargo +1.95.0 build --locked -p proteus-core --features local-aggregate-lab --bin proteus-local-aggregate
)
LAB="$W/target-core/debug/proteus-local-aggregate"
STORE="$W/target-modules/debug/proteus-session-storage-module"
```

## 3. Проверить результат в новом процессе

```bash
for fmt in sqlite-execution-log jsonl-execution-log; do
  J="$(mktemp -d "$W/$fmt.XXXXXXXX")"
  "$LAB" --root "$J" --store-worker "$STORE" --store-format "$fmt" \
    run --source demo --event first --implementation sorted --values=5,-4,10,0 --emit-admission > "$W/$fmt.run"
  "$LAB" --root "$J" --store-worker "$STORE" --store-format "$fmt" \
    show --source demo --event first > "$W/$fmt.show"
  test "$(wc -l < "$W/$fmt.run")" -eq 2
  cmp <(tail -n 1 "$W/$fmt.run") "$W/$fmt.show"
done
```

Первый процесс печатает допуск и квитанцию, второй возвращает ту же квитанцию без чисел на входе. Результат: четыре значения, сумма 11, минимум −4, максимум 10, ревизия журнала 2. Указывайте явный формат: простой `sqlite` вызывает другой лабораторный путь.

**Что проверено:** все семь опубликованных патчей совпали по Git-объектам и SHA-256, строгая сборка деревьев и обратная проверка прошли, перенаправление манифеста Cargo выполнено на этих деревьях. Шаг 3 выполнен на точной нативной паре [из 05m/0018](../pr-05m-bound-event-store/README.ru.md), результат в `cli-smoke.json`. Полную чистую сборку Cargo, новую установку и запуск Desktop по этой инструкции не проверял.
