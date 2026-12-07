# Linux: прогон двух Rust-воркеров для 06m

Этот сценарий проверяет явную замену поколения в одном Core, **не** файловый watcher, незавершённый вызов посреди переключения или обычный чат. В [точном нативном прогоне Linux](../pr-06m-native-verification/README.ru.md) оба теста прошли 2/2 с закреплённым графом библиотек и прямой сборкой Rust. Приведённый ниже отдельный рецепт обычного Cargo пока не прогонялся.

Нужны Linux x86_64, Bash, Rust 1.95.0, системный C-компилятор с LLVM `lld` и место для сборок. В `.cargo/config.toml` Core добавляет `-fuse-ld=lld`; одного GNU `ld` недостаточно. Работайте в новой папке `W`: `core/` это точная копия из [патчей](README.ru.md), `integer-span-worker/` берётся из этой же капсулы и лежит рядом с ней. Относительная ссылка в Cargo.toml указывает на SDK именно этого Core. Настройки из рабочего профиля не нужны.

```sh
set -euo pipefail
W=$(realpath "$W")
T=x86_64-unknown-linux-gnu
test "$(git -C "$W/core" write-tree)" = 312df7fb998b43c0cacb61eb4e290ee53310f409
git -C "$W/core" diff --quiet
(cd "$W/integer-span-worker" && sha256sum -c SHA256SUMS)

export TMPDIR=$(mktemp -d "$W/tmp.XXXXXXXX")
export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TARGET_DIR="$W/worker-target"
(cd "$W/integer-span-worker"; cargo +1.95.0 build --locked -j 1 --target "$T" --bins)

export PROTEUS_06H_INTEGER_SPAN_BIN="$CARGO_TARGET_DIR/$T/debug/proteus-06h-integer-span-fixture"
export PROTEUS_06L_SORTED_SPAN_BIN="$CARGO_TARGET_DIR/$T/debug/sorted"
for b in "$PROTEUS_06H_INTEGER_SPAN_BIN" "$PROTEUS_06L_SORTED_SPAN_BIN"; do
  test -f "$b" && test -x "$b" && test ! -L "$b" || exit 1
done
PROTEUS_06H_INTEGER_SPAN_SHA256=$(sha256sum "$PROTEUS_06H_INTEGER_SPAN_BIN" | cut -d' ' -f1)
PROTEUS_06L_SORTED_SPAN_SHA256=$(sha256sum "$PROTEUS_06L_SORTED_SPAN_BIN" | cut -d' ' -f1)
export PROTEUS_06H_INTEGER_SPAN_SHA256 PROTEUS_06L_SORTED_SPAN_SHA256
test "$PROTEUS_06H_INTEGER_SPAN_SHA256" != "$PROTEUS_06L_SORTED_SPAN_SHA256"
export CARGO_TARGET_DIR="$W/core-target"
cd "$W/core"
for name in configured_unary_family_runs_the_pinned_rust_worker \
  published_unary_generation_binds_its_own_worker_and_keeps_an_old_snapshot_valid; do
  id="core::module_catalog::family_witness::$name"
  log="$W/$name.log"
  cargo +1.95.0 test --locked -j 1 -p proteus-core --lib "$id" \
    -- --exact --ignored --test-threads=1 2>&1 | tee "$log"
  grep -Fx "test $id ... ok" "$log"
  grep -F 'test result: ok. 1 passed; 0 failed; 0 ignored;' "$log"
done
```

При успехе должны пройти ровно два целевых теста, по одному в каждом вызове. Нулевой отбор тестов не является успехом, даже если Cargo вернул ноль. Первый проверяет подключение A; второй должен различить реальные ответы A и B, сохранить старый снимок и оставить B после ошибки публикации. Если стандартная среда отказывается запускать один из процессов, зафиксируйте сообщение диагностики, не снижая ограничения. Не применять эти флаги к рабочей сборке.
