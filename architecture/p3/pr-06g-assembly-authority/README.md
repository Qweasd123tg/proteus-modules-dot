# 06g: план сборки использует допуск из каталога

План сборки теперь показывает версию, способ выбора и разрешённые методы из уже
проверенной привязки. Если передан другой или неполный каталог, план по-прежнему
можно построить по конфигурации: он использует ту же таблицу стандартных
контрактов, что и обычный каталог. Порядок компонентов и экспортов прежний.

В обычном случае план проходит по допущенным экспортам один раз, не ищет
заново каждый экспорт и не запускает воркеры. Изменился только диагностический
план: выбор реализации, запуск, согласование возможностей при подключении, IPC
и разрешения прежние. Поддержка новых семейств через штатный реестр остаётся
отдельным шагом PR‑06. Синтетическая версия `v999` нужна только для теста
отображения, в продукте она не доступна.

## Применение

Можно продолжить с [подготовленной пары Core 06f + Modules 06f](../pr-06f-tool-definition/cargo-pair/README.ru.md).
В ней патчи уже внесены в индекс, но `HEAD` не передвигался. Коммитить их
для применения 06g не нужно. Оставь отдельный тестовый патч v14 на потом:
его тоже можно применить в этой копии, но с ним итоговое дерево уже будет
другим.

Задай `D` как абсолютный путь к папке этого патча. Для подготовленной пары
оставь прежний `W` и укажи `C="$W/core"; M="$W/modules"`. Если проверяешь
только Core, укажи `C` как путь к отдельной копии с точным деревом 06f и
`M=`. Запускай команды только в таких одноразовых копиях.

```sh
(
  set -eu
  (cd "$D"; sha256sum -c SHA256SUMS)
  PATCH="$D/06g-core-bind-assembly-authority.patch"
  clean_core() {
    git -C "$C" diff --quiet --ignore-submodules=none || return 1
    UNTRACKED=$(git -C "$C" ls-files --others) || return 1
    test -z "$UNTRACKED"
  }

  clean_core
  test "$(git -C "$C" write-tree)" = 837e54817286e546bbe3e9f9246d78c8970747d5

  if test -n "$M"; then
    test "$(git -C "$M" write-tree)" = 4f4b462340ae91da8ae9ab8d2cb6e6757b5c474f
    UNTRACKED=$(git -C "$M" ls-files --others)
    test -z "$UNTRACKED"
    test "$(git -C "$M" diff --name-only)" = "$(printf 'Cargo.lock\nCargo.toml')"
    export CARGO_TARGET_DIR="$W/target-modules" CARGO_BUILD_BUILD_DIR="$W/target-modules"
    meta() (
      cd "$M"
      cargo +1.95.0 metadata --offline --locked --filter-platform x86_64-unknown-linux-gnu --format-version 1
    )
    meta >"$W/06g-before.json"
    cmp "$W/06f-after.json" "$W/06g-before.json"
    cp "$M/Cargo.lock" "$W/06g-before.lock"
  fi

  git -C "$C" apply --check --index --whitespace=error-all "$PATCH"
  git -C "$C" apply --index --whitespace=error-all "$PATCH"
  clean_core
  test "$(git -C "$C" write-tree)" = a42c058b7c017dfd686118311212313dbaaf6a10

  if test -n "$M"; then
    meta >"$W/06g-after.json"
    cmp "$W/06g-before.json" "$W/06g-after.json"
    cmp "$W/06g-before.lock" "$M/Cargo.lock"
  fi
)
```

Проверка останавливается, если в Core есть незастейдженные правки или
посторонние файлы, включая игнорируемые. Поэтому кэш Cargo, результаты
замеров и файлы тестовых прогонов оставляй **рядом** с исходниками, не
внутри `core` или `modules`. 06g меняет только файлы Rust в Core: исходные
Cargo.toml и Cargo.lock не меняются. В паре локальное перенаправление
и Cargo.lock Modules остаются от 06f; после 06g пересчитывать lock-файл
не нужно.

Обратная проверка для этой же копии до коммита и без последующих правок:

```sh
(
  set -eu
  PATCH="$D/06g-core-bind-assembly-authority.patch"
  git -C "$C" diff --quiet --ignore-submodules=none
  UNTRACKED=$(git -C "$C" ls-files --others)
  test -z "$UNTRACKED"
  test "$(git -C "$C" write-tree)" = a42c058b7c017dfd686118311212313dbaaf6a10
  git -C "$C" apply --reverse --check --index --whitespace=error-all "$PATCH"
  git -C "$C" apply --reverse --index --whitespace=error-all "$PATCH"
  test "$(git -C "$C" write-tree)" = 837e54817286e546bbe3e9f9246d78c8970747d5
)
```

## Что проверено

- [Проверки исходников](SOURCE-CHECKS.txt): строгое применение и обратное
  применение, побайтовое совпадение изменённых файлов и `rustfmt`.
- [Компиляция метаданных](06g-core-production-metadata.json): производственный
  Core до и после патча прошёл проверку типов с одинаковым набором зависимостей.
  Это не сборка приложения, запуск тестов или проверка его поведения.

- [Проверка типов тестов](06g-core-unit-test-typecheck.json): Rust проверил полный набор модульных тестов Core, включая оба новых. Тестовый бинарник не собирался.

Два новых теста ещё не запускались. Чтобы запустить их **после применения
патча**, из полной копии Core. Нужны Rust/Cargo 1.95.0, кэш зависимостей
и штатные C-компилятор с LLD на Linux x86-64. Прямой `cargo test` здесь
не поднимает ненужные тестам внешние Storage и Reference, в отличие от
старого `scripts/test.py`. Каждая команда должна выполнить ровно один
тест.

```sh
cd "$C"
export CARGO_TARGET_DIR="$(dirname "$C")/target-core-06g"
export CARGO_BUILD_BUILD_DIR="$CARGO_TARGET_DIR"
cargo +1.95.0 test --locked --offline -p proteus-core --lib \
  core::assembly::tests::plan_projects_only_matching_bindings_in_config_order -- --exact
cargo +1.95.0 test --locked --offline -p proteus-core --lib \
  core::assembly::tests::declaration_only_plan_does_not_admit_a_new_family_from_config -- --exact
```

Первый тест проверяет порядок вывода и несовпадение конфигурации запуска.
Второй проверяет, что неизвестное семейство по-прежнему отвергается.
