# Собрать самостоятельный Plan на согласованной паре Core 06a + Modules 06d

Эта инструкция готовит **одноразовую** пару исходников для Linux x86-64. Штатные репозитории, пользовательские сессии и ярлык Desktop не меняются. Исходный Git pin Modules указывает на старый Core без `standard_process_authority`. Здесь перенаправляются шесть зависимостей на **конкретный** соседний Core только после проверки исходных деревьев. Не коммитьте локальный манифест или полученный Cargo.lock в Modules.

## Откуда начинать

Нужны Git, Python 3.11+, Cargo/Rust 1.95.0 и для сборки штатные нативные зависимости Proteus. В чистом checkout ветки `architecture/execution-without-chat` репозитория патчей откройте эту папку. Путь к checkout обозначен `PATCH_REPO`. Выполните **только раздел 1** [инструкции 05m](../../p2/pr-05m-quickstart/README.ru.md). До перенаправления Cargo должны получиться два независимых клона под отдельным `$W`: `$W/core` со staged tree `9625403345a8c47dd06a4f62945102ddbae35401` и `$W/modules` с `577802b1cde365cfd66a755b64bc67ef6e8ba1e3`. Существующие репозитории и linked worktree не подходят.

```bash
set -euo pipefail
K="$PATCH_REPO/architecture/p3/pr-06d-quickstart"
(cd "$K"; sha256sum -c SHA256SUMS)
kit() { python3 -B "$K/prepare_06d.py" "$@" --patch-root "$PATCH_REPO" --scratch "$W"; }
kit advance --apply
kit prepare --apply
```

`advance` сверяет исходные индекс и файлы обоих клонов, шесть файлов патчей, каждое последовательное дерево и обратное применение. После `--apply` Core имеет дерево `5a379cca4edc236a2994a8ce2c8294b00237d513`, Modules — `1680d0ffcf30479de9b825630d52ab02dbe1e39c`. `prepare` ещё раз сверяет физические исходники, затем меняет только корневой Cargo.toml **в одноразовой копии Modules**. Без `--apply` обе команды только проверяют; проверка патчей может создать внутренние объекты Git, но не изменяет рабочие исходники или основной индекс.

## Проверить зависимости, затем собрать

```bash
export CARGO_TARGET_DIR="$W/target-modules" CARGO_BUILD_BUILD_DIR="$W/target-modules"
(
  cd "$W/modules"
  cargo +1.95.0 metadata --offline --filter-platform x86_64-unknown-linux-gnu --format-version 1 >"$W/plan-graph.json"
  cargo +1.95.0 metadata --offline --locked --filter-platform x86_64-unknown-linux-gnu --format-version 1 >"$W/plan-locked.json"
)
cmp "$W/plan-graph.json" "$W/plan-locked.json"
kit metadata --json "$W/plan-locked.json"
(
  cd "$W/modules"
  cargo +1.95.0 build --offline --locked -j2 -p proteus-plan-tool-module
  cargo +1.95.0 test --offline --locked -j2 -p plan-tool --lib
)
"$W/target-modules/debug/proteus-plan-tool-module" --version
```

Первый `metadata` пишет Cargo.lock в одноразовой копии; дальше используется `--locked`. На машине без кэша crates.io режим `--offline` может остановиться; нужен локальный кэш зависимостей или их обычная предварительная загрузка. Формат контракта Plan и манифест поставки не меняются. Это не сборка Desktop/Portable и не проверка реального чата.

**Проверено здесь:** два прямых/обратных шага Core и четыре Modules, применение в двух одноразовых checkout, переключение шести объявленных зависимостей, два по содержимому одинаковых ответа Cargo metadata. Граф для Linux содержит 342 пакета; девять пакетов Core взяты из одного локального Core, в том числе новый `proteus-content-types`. Все 365 записей внешнего реестра в Cargo.lock совпали целиком. Четыре отрицательных контроля подтвердили отказ при постороннем игнорируемом каталоге, повторном перенаправлении, подменённом lockfile и пропущенной связи Plan → SDK. Чистую компиляцию приведёнными командами здесь **не запускали**; отдельно есть [проверка 22 ответов нативных процессов](../pr-06d-typed-plan/README.ru.md).
