# Proteus: первый запуск без чата, 05e + 0012/0013 + 05f

Проверка на **Linux и пустых временных данных**, в отдельной копии. Она не меняет ярлык, установленное приложение, `main` или существующие чаты. Нужны Git, Bash, Python 3.11+, Rust/Cargo 1.95.0 и обычные нативные зависимости Proteus.

[Экспериментальная ветка, PR #1926](https://github.com/Qweasd123tg/proteus-modules-dot/pull/1926) · [Закреплённая серия из 39 патчей 05e](https://github.com/Qweasd123tg/proteus-modules-dot/blob/b8b0f8ff1275e3781745c80ff5771ac91ebbca94/architecture/p2/pr-05e-reproduce/series.tsv)

## 1. Исходники: 39 патчей 05e, затем три дополнения

В одном Bash-терминале:

```bash
set -euo pipefail
W="$(cd "$(mktemp -d)" && pwd -P)"
git clone --no-checkout https://github.com/Qweasd123tg/proteus-modules-dot.git "$W/dot"
git -C "$W/dot" fetch origin refs/pull/1926/head
git clone --no-checkout https://github.com/Proteus-harness/Proteus-core.git "$W/core"
git clone --no-checkout https://github.com/Proteus-harness/Proteus-modules.git "$W/modules"
git -C "$W/core" checkout --detach 339d1582ac9b197b5c83e000545daf628b0e1bef
git -C "$W/modules" checkout --detach d6375caeeb948e7da9d495f2fe224e7d500ad25c

DOT=b8b0f8ff1275e3781745c80ff5771ac91ebbca94
read_dot() { git -C "$W/dot" show "$DOT:architecture/p2/$1"; }
for f in apply-series.py series.tsv prepare_cargo_05e.py; do
  read_dot "pr-05e-reproduce/$f" > "$W/$f"
done
(
  cd "$W"
  sha256sum -c <<'SUMS'
0b804a632e0bb4a6779c83fe1fc4d33c1af13321a229b2b94fb6aa6c1d54ca82  apply-series.py
3214d3a82b8cefe27e09ee55882d3314ddd61f34a2cc9b3a5f89ecdbd5fa4927  series.tsv
112a21d284bc640568f1da68df745434869f81ba9d78c30059d90422980a6735  prepare_cargo_05e.py
SUMS
)
python3 -B "$W/apply-series.py" --dot "$W/dot" --core "$W/core" --modules "$W/modules" --apply

read_dot pr-04-shared-sqlite-prefix-visit/0012-strict-sqlite-prefix.patch > "$W/0012.patch"
read_dot pr-04-live-execution-pin/0013-execution-log-pin.patch > "$W/0013.patch"
read_dot pr-05f-admission-notice/core.patch > "$W/05f.patch"
(
  cd "$W"
  sha256sum -c <<'SUMS'
fca08ba79f9a5f84cd1804e6f2ed5024da0f29f6ef0b5f8c81f502f19ee24cf5  0012.patch
82742b645a64b2d34de0924a969838a05afebd4abf14d0d358ad1f5b7cf23ca0  0013.patch
173cf90863466eb7761cd6cff5aa746936c00c737fae7a343a2436d009067bfe  05f.patch
SUMS
)
apply_step() {
  git -C "$W/$1" apply --index --whitespace=nowarn "$W/$2"
  test "$(git -C "$W/$1" write-tree)" = "$3"
}
apply_step modules 0012.patch ec17e900b686f95cd578ecad654ff9853efb49ca
apply_step modules 0013.patch 6cf48a4b350cc1eb0f31abb48cb6002f319685bb
apply_step core 05f.patch 3275258e8e061b4217f98dfbb28e4c2e8188773f
```

Шаг 05e проверяет каждый патч и обратное применение в отдельном индексе Git. После 05e Core: `656e5d2c9fd5b7b257c8c1bfc3e455175241d364`, Modules: `d22805f5d4bae74b2592d74875f4b9ec927e8d73`. Не применяйте остальное из PR: 0014 добавляет отдельный тест, 0015 относится к дальнейшему извлечению механики JSONL, а 05g–05i содержат контрольные сценарии, не новые продуктовые патчи для этого запуска.

## 2. Сборка согласованной пары

Подготовка Cargo из старой инструкции принимает только прежнее дерево. В копии проверяющего скрипта меняем ровно три контрольных идентификатора, оставляя проверку файлов и шести локальных зависимостей Core без изменений.

```bash
sed -e 's/^DOT_SNAPSHOT = "fd6fdc0f72a286d868f76f49e38a1851de6c32a6"/DOT_SNAPSHOT = "b8b0f8ff1275e3781745c80ff5771ac91ebbca94"/' \
    -e 's/^CORE_TREE = "656e5d2c9fd5b7b257c8c1bfc3e455175241d364"/CORE_TREE = "3275258e8e061b4217f98dfbb28e4c2e8188773f"/' \
    -e 's/^MODULES_TREE = "d22805f5d4bae74b2592d74875f4b9ec927e8d73"/MODULES_TREE = "6cf48a4b350cc1eb0f31abb48cb6002f319685bb"/' \
    "$W/prepare_cargo_05e.py" > "$W/prepare_cargo_05f.py"
python3 -B "$W/prepare_cargo_05f.py" --scratch "$W" --apply

(
  cd "$W/modules"
  export CARGO_TARGET_DIR="$W/target-modules" CARGO_BUILD_BUILD_DIR="$W/target-modules"
  cargo +1.95.0 metadata --format-version 1 \
    --features proteus-session-storage-module/private-record-store > "$W/modules-metadata.json"
  python3 -B "$W/prepare_cargo_05f.py" --scratch "$W" --verify-metadata "$W/modules-metadata.json"
  cargo +1.95.0 build --locked -p proteus-session-storage-module --features private-record-store
)
(
  cd "$W/core"
  export CARGO_TARGET_DIR="$W/target-core" CARGO_BUILD_BUILD_DIR="$W/target-core"
  cargo +1.95.0 build --locked -p proteus-core --features local-aggregate-lab --bin proteus-local-aggregate
)
LAB="$W/target-core/debug/proteus-local-aggregate"
STORE="$W/target-modules/debug/proteus-session-storage-module"
test -x "$LAB"
test -x "$STORE"
```

`metadata` обновляет только копию `Modules/Cargo.lock` после изменения путей в локальном `Cargo.toml`. Если весь Cargo-кэш уже заполнен, можно добавить `--offline` к трём командам Cargo. Проверяйте **эти два бинарника**, не установленный воркер: несовместимый воркер может оставить занятую резервацию. При ошибке такого запуска создайте новый временный корень.

## 3. Два запуска и чтение в новом процессе

```bash
for fmt in sqlite-execution-log jsonl-execution-log; do
  J="$(mktemp -d "$W/$fmt.XXXXXXXX")"
  "$LAB" --root "$J" --store-worker "$STORE" --store-format "$fmt" \
    run --source demo --event first --implementation sorted --values=5,-4,10,0 --emit-admission | tee "$W/$fmt.run"
  "$LAB" --root "$J" --store-worker "$STORE" --store-format "$fmt" \
    show --source demo --event first | tee "$W/$fmt.show"
  test "$(wc -l < "$W/$fmt.run")" -eq 2
  cmp <(tail -n 1 "$W/$fmt.run") "$W/$fmt.show"
done
```

В `run` сначала строка `{"kind":"admitted","execution_id":"…"}`, затем квитанция `sequence: 2` с тем же ID и результатом: `count: 4, sum: 11, min: -4, max: 10`. Отдельный процесс `show` печатает ту же квитанцию без массива чисел. Флаг формата обязателен: просто `sqlite` или запуск без флага открывает прежний лабораторный формат, в котором `--emit-admission` специально недоступен.

**Что проверено.** Строго наложены три дополнения после 05e, получены указанные деревья; скрипт точной подготовки путей Cargo завершился успешно. Команды запуска проверены в обоих форматах на ранее собранной нативной паре: две строки на `run` и точное совпадение квитанции у `show`. Новая полная Cargo-сборка по этой инструкции не запускалась. Порядок до вычисления, обрыв ACK, отмена и отказ отдельно проверены в [05f](https://github.com/Qweasd123tg/proteus-modules-dot/blob/b8b0f8ff1275e3781745c80ff5771ac91ebbca94/architecture/p2/pr-05f-admission-notice/native-admission.json), [05g](https://github.com/Qweasd123tg/proteus-modules-dot/blob/b8b0f8ff1275e3781745c80ff5771ac91ebbca94/architecture/p2/pr-05g-real-worker-crash/README.ru.md), [05h](https://github.com/Qweasd123tg/proteus-modules-dot/blob/b8b0f8ff1275e3781745c80ff5771ac91ebbca94/architecture/p2/pr-05h-native-cancellation/README.ru.md) и [05i](https://github.com/Qweasd123tg/proteus-modules-dot/blob/b8b0f8ff1275e3781745c80ff5771ac91ebbca94/architecture/p2/pr-05i-domain-refusal/domain.native.json). Это закрытый пример выполнения, не Desktop/Portable, не новый публичный API и не полный перенос хранилища.
