#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
deps=${DEPS:?set DEPS to the locked Rust 1.95.0 dependencies}
mkdir -p bin
r=(rustc +1.95.0 --edition 2024 -C strip=debuginfo -Dwarnings -L "dependency=$deps")
anyhow=(--extern "anyhow=$deps/libanyhow-d1ff57989e158959.rlib")
memchr=(--extern "memchr=$deps/libmemchr-3ccca06e46d831b8.rlib")
serde=(--extern "serde=$deps/libserde-94af5420a19b23ce.rlib")
serde_json=(--extern "serde_json=$deps/libserde_json-665245f5f2b649a8.rlib")
ureq=(--extern "ureq=$deps/libureq-34e18dcd9f985b90.rlib")
for v in before after stack-before stack-after; do
  kd=("${r[@]}" --crate-name proteus_extension --cfg 'feature="http-api"'
      "${anyhow[@]}" "${memchr[@]}" "${serde[@]}" "${serde_json[@]}" "${ureq[@]}")
  "${kd[@]}" --test "$v/sdk/src/lib.rs" -o "bin/$v-sdk-test"
  "bin/$v-sdk-test" --test-threads=1 > "$v/sdk-tests.log"
  grep 'test result:' "$v/sdk-tests.log"
  "${kd[@]}" --crate-type rlib -O "$v/sdk/src/lib.rs" -o "bin/libproteus_extension_${v//-/_}.rlib"
  pkg=("${r[@]}" --extern "proteus_extension=$PWD/bin/libproteus_extension_${v//-/_}.rlib" "${serde_json[@]}")
  "${pkg[@]}" -O fixture.rs -o "bin/$v-probe"
  "bin/$v-probe" > "$v/probe.log"
  grep '^WIRE ' "$v/probe.log" > "$v/probe-wire.log"
  grep '^WORK ' "$v/probe.log"
  for ext in context tps; do
      "${pkg[@]}" --test "$PWD/scope/$ext/main.rs" -o "bin/$v-$ext-test"
      "bin/$v-$ext-test" --test-threads=1 > "$v/$ext-tests.log"
      grep 'test result:' "$v/$ext-tests.log"
      "${pkg[@]}" -O "$PWD/scope/$ext/main.rs" -o "bin/$v-$ext"
  done
done
cmp before/probe-wire.log after/probe-wire.log
cmp stack-before/probe-wire.log stack-after/probe-wire.log
