#!/usr/bin/env bash
set -euo pipefail
D=${DEPS:?locked SDK dependencies directory}
SDK_SOURCE=${SDK_SOURCE:?exact SDK source directory}
mkdir -p diagnostic/sdk
cp -R "$SDK_SOURCE" diagnostic/sdk/
python3 instrument.py
EXTERNS=()
for name in anyhow memchr serde serde_json ureq; do
  l=$(find "$D" -maxdepth 1 -name "lib${name}-*.rlib" -print -quit)
  [ -n "$l" ]
  EXTERNS+=(--extern "$name=$l")
done
R=(rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$D")
"${R[@]}" "${EXTERNS[@]}" --crate-name proteus_extension --cfg 'feature="http-api"' --crate-type=rlib diagnostic/sdk/src/lib.rs -o diagnostic/libproteus_extension.rlib
for v in before after stack-before stack-after; do
  cp work-count.rs "$v/"
  "${R[@]}" --extern proteus_extension=diagnostic/libproteus_extension.rlib "$v/work-count.rs" -o "$v/work-count"
  method=baseline; if [[ $v == *after ]]; then method=indexed; fi
  "$v/work-count" "$method" >"$v/work-count.log"
done
if before/work-count indexed >negative.log 2>&1; then exit 1; fi
grep 'extra-setting lookup comparisons' negative.log
