#!/usr/bin/env bash
set -euo pipefail
for v in before after stack-before stack-after; do
  cp fixture.rs "$v/"
  rustc +1.95.0 --test --edition 2024 -Dwarnings "$v/sdk/src/format.rs" -o "$v/format-tests"
  "$v/format-tests" >"$v/format-tests.log"
  rustc +1.95.0 -O --edition 2024 -Dwarnings "$v/fixture.rs" -o "$v/fixture"
  "$v/fixture" oracle >"$v/numbers.tsv"
  "$v/fixture" allocations "${v#stack-}" >"$v/allocations.tsv"
done
cmp before/numbers.tsv after/numbers.tsv
cmp stack-before/numbers.tsv stack-after/numbers.tsv
if before/fixture allocations after >negative.log 2>&1; then exit 1; fi
grep 'caption allocation count' negative.log
