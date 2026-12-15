#!/bin/bash
set -euo pipefail
source "${PROTEUS_RUST_ENV:-../.proteus-toolchain/env}"
t="${PROTEUS_TEST_RLIB_ROOT:-../arch141-desktop/fixture/target/debug/build}"
opts=(--edition 2024 -Cdebuginfo=0 -Cstrip=symbols -Ccodegen-units=4 -Copt-level=0)
for p in "$t"/*/*/out; do opts+=(-L "dependency=$p"); done
for l in sha2 serde serde_json; do
 libs=("$t"/*/*/out/lib"$l"-*.rlib)
 test "${#libs[@]}" == 1; test -f "${libs[0]}"
 opts+=(--extern "$l=${libs[0]}")
done
