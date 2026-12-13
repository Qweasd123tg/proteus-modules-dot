#!/usr/bin/env bash
# Optional independent Cargo replay. Use *unmodified* clones, not your working tree.
# Usage: bash rerun.sh /path/to/Proteus-core /path/to/the.patch [--count]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
core=$(realpath "${1:?Core clone}")
change=$(realpath "${2:?TUI patch}")
mode=${3:-}
[[ -z "$mode" || "$mode" == --count ]]
export PYTHONDONTWRITEBYTECODE=1 CARGO_INCREMENTAL=0
[[ $(sha256sum < "$change" | cut -d' ' -f1) == ec155d23a677615e3eeb5cf47ddb00d264fe5b819d7ba8ab402f5c65c7d0ad25 ]]
d=$(mktemp -d)
echo "Isolated replay: $d"
ref=fc1ddced02f26048d2e0145048ed88f2109f5763
for side in before after; do
    w="$d/$side"
    mkdir "$w"
    git -C "$core" archive "$ref" | tar -xf - -C "$w"
    if [[ $side == after ]]; then
        (cd "$w"; git apply "$change")
    fi
    args=("$side" "$w" "$w.ext")
    if [[ -n "$mode" ]]; then args+=(--count); fi
    python3 "$here/stage.py" "${args[@]}" > "$w.sources"
    (cd "$w.ext"; sha256sum -c "$w.sources") > "$w.check"
    cp "$w.ext/crates/proteus-tui/src/"{conversation,children}.rs "$w/crates/proteus-tui/src/"
    (
        cd "$w"
        export CARGO_TARGET_DIR="$w/target"
        if [[ -n "$mode" ]]; then
            names=(resident_tail)
        else
            cargo test --locked -p proteus-tui --lib -- --skip 'conversation::arch19::' --test-threads=1 > "$w.stock.log" 2>&1
            names=(diff resident_tail children large)
        fi
        for name in "${names[@]}"; do
            cargo test --locked -p proteus-tui --lib -- --exact "conversation::arch19::$name" --nocapture > "$w.$name.log" 2>&1
        done
    )
done
if [[ -n "$mode" ]]; then
    python3 "$here/compare.py" "$d/before" "$d/after" --count
else
    python3 "$here/traces.py" "$d/before" "$d/after"
fi
