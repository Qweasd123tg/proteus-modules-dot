# Cargo: Core 06e + Modules 06d

На **временной** паре сборочные зависимости согласуются и с 06e. После перехода с Core 06a появился один локальный пакет `proteus-model-contracts` и одна новая ссылка на него из `proteus-contracts`. Пакет использует уже присутствующий `serde`. Все 365 записей внешнего реестра и остальные пакеты, ребра и активные возможности в графе остались прежними.

Сначала выполните [инструкцию 06d](../../pr-06d-quickstart/README.ru.md) до проверки `kit metadata` включительно. Сборка для этой сравнительной проверки не нужна. Нужна та же изолированная папка `$W` с подготовленными `core` и `modules`, включая локальное перенаправление путей и первый решённый Cargo.lock. `$PATCH_REPO` обозначает checkout репозитория патчей.

```bash
set -euo pipefail
D="$PATCH_REPO/architecture/p3/pr-06e-model-capabilities"
C="$W/core"
M="$W/modules"
T="$D/06e-core-model-capabilities.patch"
(cd "$D/cargo-pair"; sha256sum -c SHA256SUMS)
printf '%s  %s\n' e94d2558c5cba2404a2c073d4e6c9ef8b654fac3239d1f013e5e7f60e78f1ae3 "$T" | sha256sum -c -
test "$(git -C "$C" write-tree)" = 5a379cca4edc236a2994a8ce2c8294b00237d513
test "$(git -C "$M" write-tree)" = 1680d0ffcf30479de9b825630d52ab02dbe1e39c
export CARGO_TARGET_DIR="$W/target-modules" CARGO_BUILD_BUILD_DIR="$W/target-modules"

meta() (
  cd "$M"
  cargo +1.95.0 metadata --offline "$@" --filter-platform x86_64-unknown-linux-gnu --format-version 1
)
meta --locked >"$W/06a-06d.json"
cp "$M/Cargo.lock" "$W/06a-06d.lock"
git -C "$C" apply --check --index --whitespace=error-all "$T"
git -C "$C" apply --index --whitespace=error-all "$T"
test "$(git -C "$C" write-tree)" = de76e360a84d3ba5f73d9a539008a02c9cdceeb9
meta >"$W/06e-06d-first.json"
meta --locked >"$W/06e-06d-locked.json"
cmp "$W/06e-06d-first.json" "$W/06e-06d-locked.json"
python3 -B "$D/cargo-pair/compare_cargo.py" --scratch "$W" \
  --before-json "$W/06a-06d.json" --after-json "$W/06e-06d-locked.json" \
  --before-lock "$W/06a-06d.lock" --after-lock "$M/Cargo.lock"
```

Первый запуск после 06e обновляет только lockfile в этой одноразовой копии Modules. Повторный запуск с `--locked` не меняет его. Для повторения со стандартным чистым кэшем сначала загрузите обычные зависимости проекта; без них офлайн разрешение невозможно. Не переносите лабораторный Cargo.toml или Cargo.lock в основной репозиторий.

**Граница проверки:** точные исходные деревья и Cargo 1.95.0, Linux x86-64, успешное офлайн-разрешение и повторное `--locked`. Не прогонялись чистая компиляция Plan на Core 06e, полная поставка или открытие обычного чата. Нативные результаты Plan относятся к Core 06a.
