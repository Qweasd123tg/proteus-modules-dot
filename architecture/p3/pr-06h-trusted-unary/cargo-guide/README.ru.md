# 06h: собрать воркер отдельно и проверить настоящий Core

Linux x86-64, Rust/Cargo 1.95.0, локальный кэш crates.io, Python 3.11+,
C-компилятор и LLD для нативной сборки. Всё делается в одноразовом `$W`,
не в рабочем репозитории и не в `main`. `D` — абсолютная папка семи
патчей 06h, `S` — папка пакета исходников воркера с его `SHA256SUMS`,
`K` — эта папка. В `$W/core` уже наложен 06g по своей инструкции.
Билды и временные файлы размещай рядом с исходниками на томе с запасом
в несколько ГиБ. Новый каталог `$W/tmp-06h` будет использован для копирования
исполняемого файла и тестовых временных файлов; том должен разрешать запуск.

## 1. Применить точные исходники и заморозить lock

```sh
(
  set -eu
  W=$(realpath "$W"); C="$W/core"; F="$W/integer-span-worker"
  (cd "$K"; sha256sum -c SHA256SUMS)
  (cd "$D"; sha256sum -c <<'SUMS'
1e97d2cc38163f7844cf6581e129eb27db0ddb5c5416200fb69e0e0b71443bc5  06h-protocol-unary-family.patch
6b0189c19c2d9b4bac359dde339241b2f446abfabaa6ceba5a02f4c9384a0577  06h-sdk-run-unary-family.patch
be3cf5349898807ae25d73f1820a4f86fe4a52cedd74e69ff18af1725608c633  06h-core-trusted-unary-catalog.patch
f1349b98447e97a7dd60b95277d8731e2b14bd0d96894e3688b8ef8c92844384  06h-host-unary-single-export.patch
f845136ae95e2e29d19f908a729807d1c5c4fcb8e2cc4c810397bbf80f42788e  06h-core-unary-family-witness.patch
805100f78d9c1ec91ace4db1b92c7c91535aca9587f31704afce10396c948b69  06h-test-unary-single-export.patch
0532cff0d598b15a783cb19af0383902fbfd128101199abf581df4e5ecd4e937  06h-real-config-loader-witness.patch
SUMS
  )
  (cd "$S"; sha256sum -c SHA256SUMS)
  test "$(git -C "$C" write-tree)" = a42c058b7c017dfd686118311212313dbaaf6a10
  git -C "$C" diff --quiet --ignore-submodules=none
  UNTRACKED=$(git -C "$C" ls-files --others); test -z "$UNTRACKED"
  test ! -e "$F"; test ! -L "$F"
  for p in 06h-protocol-unary-family.patch 06h-sdk-run-unary-family.patch 06h-core-trusted-unary-catalog.patch; do
    git -C "$C" apply --check --index --whitespace=error-all "$D/$p"
    git -C "$C" apply --index --whitespace=error-all "$D/$p"
  done
  test "$(git -C "$C" write-tree)" = 730af3b5b74978757a41e281da6dfd3ce7fd7ee5
  p="$D/06h-host-unary-single-export.patch"
  git -C "$C" apply --check --index --whitespace=error-all "$p"
  git -C "$C" apply --index --whitespace=error-all "$p"
  test "$(git -C "$C" write-tree)" = 5d43f1ef15c2fe297072685371708ec5f4a690c1
  for p in 06h-core-unary-family-witness.patch 06h-test-unary-single-export.patch 06h-real-config-loader-witness.patch; do
    git -C "$C" apply --check --index --whitespace=error-all "$D/$p"
    git -C "$C" apply --index --whitespace=error-all "$D/$p"
  done
  test "$(git -C "$C" write-tree)" = 771be2557a2507552d47d08a903a397913ca32dc
  git -C "$C" diff --quiet --ignore-submodules=none

  mkdir -p "$F/src"
  mkdir -m 700 "$W/tmp-06h"
  cp "$S/integer-span-worker/Cargo.toml" "$F/Cargo.toml"
  cp "$S/integer-span-worker/src/main.rs" "$S/integer-span-worker/src/contract.rs" "$F/src/"
  # Только новый lock воркера. Core Cargo.lock остаётся прежним.
  cp "$C/Cargo.lock" "$F/Cargo.lock"
  export CARGO_TARGET_DIR="$W/target-06h-worker" CARGO_BUILD_BUILD_DIR="$W/target-06h-worker" TMPDIR="$W/tmp-06h"
  (
    cd "$F"
    cargo +1.95.0 metadata --offline --filter-platform x86_64-unknown-linux-gnu --format-version 1 > /dev/null
    cargo +1.95.0 metadata --offline --locked --filter-platform x86_64-unknown-linux-gnu --format-version 1 >"$W/06h-worker-graph.json"
  )
  python3 -B "$K/check_worker_graph.py" "$C" "$F" "$W/06h-worker-graph.json"
)
```

Проверка подтвердила этот способ разрешения без компиляции: 97 пакетов
в графе Linux, 8 из исходников, обе зависимости SDK/Protocol берутся из
соседнего Core и без включённого `host`. Точный lock воркера содержит
150 записей, из них 142 из реестра, без новых версий/источников/checksum
относительно Core. Это не означает, что воркер не использует Contracts
или транзитивные зависимости; `tokio` с `sync` остаётся. Если offline
разрешение остановилось, не правь Core Cargo.lock и не подменяй SDK.

## 2. Только по готовности к нативной сборке и тестам

Вариант ниже планирует отдельную сборку воркера и запускает точные тесты
Core **вне** общего `scripts/test.py`: внешние Storage/Reference им не нужны.

```sh
(
  set -eu
  W=$(realpath "$W"); C="$W/core"; F="$W/integer-span-worker"
  export TMPDIR="$W/tmp-06h" CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
  export CARGO_TARGET_DIR="$W/target-06h-worker" CARGO_BUILD_BUILD_DIR="$W/target-06h-worker"
  (
    cd "$F"
    cargo +1.95.0 test --offline --locked -j 1 --bin proteus-06h-integer-span-fixture
    cargo +1.95.0 build --offline --locked -j 1 --bin proteus-06h-integer-span-fixture \
      --message-format=json-render-diagnostics >"$W/06h-worker-build.jsonl"
  )
  BIN=$(python3 -B - "$W/06h-worker-build.jsonl" <<'PY'
import json, sys
from pathlib import Path
name = "proteus-06h-integer-span-fixture"
matches = set()
for line in Path(sys.argv[1]).read_text().splitlines():
    msg = json.loads(line)
    if (msg.get("reason") == "compiler-artifact" and msg["target"]["name"] == name
        and msg["target"]["kind"] == ["bin"] and msg.get("executable")):
        matches.add(msg["executable"])
if len(matches) != 1:
    raise SystemExit("expected one Cargo worker executable")
print(matches.pop())
PY
  )
  case "$BIN" in "$W"/target-06h-worker/*) ;; *) exit 1 ;; esac
  test -f "$BIN"; test -x "$BIN"; test ! -L "$BIN"
  PROTEUS_06H_INTEGER_SPAN_SHA256=$(sha256sum "$BIN" | cut -d " " -f 1)
  test "${#PROTEUS_06H_INTEGER_SPAN_SHA256}" -eq 64
  export PROTEUS_06H_INTEGER_SPAN_SHA256
  export PROTEUS_06H_INTEGER_SPAN_BIN="$BIN"
  printf '%s  %s\n' "$PROTEUS_06H_INTEGER_SPAN_SHA256" "$BIN" >"$W/06h-worker-binary.sha256"
  export CARGO_TARGET_DIR="$W/target-06h-core" CARGO_BUILD_BUILD_DIR="$W/target-06h-core"
  cd "$C"
  test "$(git write-tree)" = 771be2557a2507552d47d08a903a397913ca32dc
  git diff --quiet --ignore-submodules=none
  cargo +1.95.0 test --offline --locked -j 1 -p proteus-core --lib \
    core::module_catalog::family_witness::unary_config_requires_a_trusted_non_conflicting_registration -- --exact
  cargo +1.95.0 test --offline --locked -j 1 -p proteus-core --lib \
    core::module_catalog::family_witness::unary_components_reject_extra_exports_but_standard_order_is_unchanged -- --exact
  cargo +1.95.0 test --offline --locked -j 1 -p proteus-core --lib \
    core::module_catalog::family_witness::configured_unary_family_runs_the_pinned_rust_worker -- --exact --ignored
)
```

Ожидания: сначала 2 теста арифметики и разбора на стороне воркера, потом
по 1 тесту каждой из трёх команд Core. Пустой выбор тестов не считается успехом. Все три теста читают временный JSON через штатный загрузчик. Не добавляй `module_config` для нового семейства: пока пустая конфигурация получается по умолчанию. Последний тест Core
реально запускает сверенную приватную копию воркера, через `/bin/sh`
отмечает запуск, проверяет два ответа, отсутствие старта при отказах
привязки и отсутствие объявленных методов обратного вызова. SHA передаётся
**при компиляции** этого теста; не подставляй готовый бинарник извне.
Число попыток обратных вызовов и полный корпус запросов этот тест отдельно
не измеряет. Здесь проверены исходники, манифесты и офлайн lock; нативные
команды и сквозной прогон из этого руководства **ещё не выполнены**.

Три сценария с настоящим загрузчиком [прошли проверку типов](../evidence/06h-real-loader-native-attempt.json). Попытка полной нативной сборки Core остановилась до линковки (`SIGKILL`); ни один из трёх тестов не запускался.

**Обновление:** альтернативная прямая сборка Rust 1.95 без оптимизаций успешно собрала точный тестовый Core и [выполнила все три сценария](../evidence/06h-real-loader-native-pass.json), включая реальный запуск закреплённого Rust-воркера. Она использовала лабораторный профиль зависимостей и не заменяет проверку штатной сборки Cargo.
