#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 2 ]]; then
  printf 'Usage: %s /absolute/path/to/rustc /absolute/path/to/target/debug/deps\n' "$0" >&2
  exit 2
fi
compiler="$(realpath -- "$1")"
deps="$(realpath -- "$2")"
source_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
available="$(df -Pk "$PWD" | awk 'END {print $4}')"
[[ "$available" -ge $(( 2*1024*1024 + 64*1024 )) ]] || {
  printf 'Need at least 2 GiB + 64 MiB available in the output directory.\n' >&2
  exit 2
}
[[ "$("$compiler" --version)" == 'rustc 1.95.0 (59807616e 2026-04-14)' ]] || {
  printf 'Use the pinned Rust compiler.\n' >&2
  exit 2
}
(
  cd -- "$deps"
  sha256sum -c <<'SHA'
c958e2e510b4744111a30ff2a6c1cc16cfcf82f327d34ee7d22a9a1dcb7d96df  libproteus_contracts-1a07753ad7053990.rlib
34992d597ee9fe5a8381722df07c986844b5e3eb44daa581bbe7a1e5b2edb3ef  libserde_json-0c2db38e8ee8b732.rlib
350e088767a2630569ab685e45614dab1a86b02c4820b630aabcaf0166e96653  libserde-da416b451d7cedae.rlib
SHA
)
out="$(mktemp -d "$PWD/typed-acceptance-replay.XXXXXXXX")"
mkdir -- "$out/tmp"
TMPDIR="$out/tmp" "$compiler" --edition=2024 --test "$source_dir/witness.rs" \
  -L "dependency=$deps" \
  --extern "proteus_contracts=$deps/libproteus_contracts-1a07753ad7053990.rlib" \
  --extern "serde_json=$deps/libserde_json-0c2db38e8ee8b732.rlib" \
  --extern "serde=$deps/libserde-da416b451d7cedae.rlib" \
  -o "$out/proof-elf"
"$out/proof-elf" --test-threads=1 | tee "$out/test.log"
sha256sum -- "$out"/{proof-elf,test.log}
