#!/usr/bin/env bash
set -euo pipefail
export CARGO_PKG_VERSION=0.1.0
D=${DEPS:?locked SDK dependencies}
SDK=$(find "$D" -maxdepth 1 -name 'libproteus_extension-*.rlib' -print -quit)
JSON=$(find "$D" -maxdepth 1 -name 'libserde_json-*.rlib' -print -quit)
for v in before after stack-before stack-after; do
  rustc +1.95.0 --edition 2024 -Dwarnings -L "dependency=$D" --extern "proteus_extension=$SDK" --extern "serde_json=$JSON" "$v/packages/files/src/main.rs" -o "$v/files"
done
python3 live-panel.py
