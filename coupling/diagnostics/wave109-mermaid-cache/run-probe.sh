#!/usr/bin/env bash
set -euo pipefail
D=${DEPS:?locked dependency directory}
python3 instrument.py
EXTERNS=()
for name in anyhow serde serde_json; do
  libr=$(find "$D" -maxdepth 1 -name "lib${name}-*.rlib" -print -quit)
  [ -n "$libr" ]
  EXTERNS+=(--extern "$name=$libr")
done
for v in before after; do
  rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$D" "${EXTERNS[@]}" --extern proteus_extension=libproteus_extension.rlib --test "$v/probe/main.rs" -o "$v/instrumented"
  expected=0; if [[ $v == after ]]; then expected=1; fi
  EXPECT_SINGLE_SUM="$expected" "$v/instrumented" size_accounting_is_single_pass_when_multiple_drawings_expire --nocapture > "$v/probe.log"
  grep '^cache:' "$v/probe.log" > "$v/cache.ndjson"
  grep '^visits:' "$v/probe.log"
done
cmp before/cache.ndjson after/cache.ndjson
if EXPECT_SINGLE_SUM=1 before/instrumented size_accounting_is_single_pass_when_multiple_drawings_expire >baseline-control.log 2>&1; then exit 1; fi
grep 'summation item visits under byte pressure' baseline-control.log
