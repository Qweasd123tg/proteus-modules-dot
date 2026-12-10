#!/usr/bin/env bash
set -euo pipefail
D=${DEPS:?locked SDK dependency directory}
SDK_SOURCE=${SDK_SOURCE:?exact sdk/src/lib.rs path}
EXTERNS=()
for name in anyhow memchr serde serde_json ureq; do
  l=$(find "$D" -maxdepth 1 -name "lib${name}-*.rlib" -print -quit)
  [ -n "$l" ]
  EXTERNS+=(--extern "$name=$l")
done
R=(rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$D" -C opt-level=3)
mkdir -p benchmark
"${R[@]}" "${EXTERNS[@]}" --crate-name proteus_extension --cfg 'feature="http-api"' --crate-type=rlib "$SDK_SOURCE" -o benchmark/libproteus_extension.rlib
for v in before after; do
  cp fixture.rs "$v/"
  "${R[@]}" --extern proteus_extension=benchmark/libproteus_extension.rlib "$v/fixture.rs" -o "$v/bench"
  : >"$v/bench-optimized.log"
done
for i in 1 2 3; do
  for v in before after after before; do
    "$v/bench" bench >>"$v/bench-optimized.log"
  done
done
python3 - <<'PY'
from statistics import median
from pathlib import Path
for n in [1,2,4,8,64,256]:
 for v in ["before","after"]:
  times=[int(l.split()[-1])/10**6 for l in Path(v,"bench-optimized.log").read_text().splitlines() if l.startswith(f"{n} ")]
  print(n,v,min(times),median(times),max(times))
PY
