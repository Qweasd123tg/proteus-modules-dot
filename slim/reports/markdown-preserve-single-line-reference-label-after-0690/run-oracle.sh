#!/usr/bin/env bash
set -euo pipefail
: "${CARGO_TARGET_DIR:?}" "${OUT:?}"
test "$#" -eq 2
cd "$(dirname "$0")"
md=$(find "$CARGO_TARGET_DIR/debug" -name 'libmarkdown-*.rlib' -print -quit)
serde=$(find "$CARGO_TARGET_DIR/debug" -name 'libserde_json-*.rlib' -print -quit)
test -f "$md" && test -f "$serde"
deps=()
while IFS= read -r p; do deps+=(-L "dependency=$p"); done < <(
    find "$CARGO_TARGET_DIR/debug" \( -name '*.rlib' -o -name '*.rmeta' -o -name '*.so' \) -printf '%h\n' | sort -u
)
mkdir -p "$OUT"
rustc --edition=2024 --extern "markdown=$md" --extern "serde_json=$serde" "${deps[@]}" labels.rs -o "$OUT/labels"
python3 -B labels-wire.py "$OUT/labels" "$1" "$2"
