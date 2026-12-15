#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
src=();for p in "$@";do src+=("$(realpath "$p")");done
cd "$here";source flags.sh
rustc --version
d=${PROTEUS_WIDGET_TEST_TMP:-}
if [[ -z $d ]];then d=$(mktemp -d);trap 'rm -rf -- "$d"' EXIT;fi
mkdir -p "$d"
space(){ test "$(df -Pm "$d" | awk 'NR==2{print $4}')" -ge "${PROTEUS_MIN_TMP_MIB:-315}"; }
for x in "${src[@]}";do
  python3 make.py "$x" "$d"
  space
  rustc "${opts[@]}" "$d/main.rs" -o "$d/fixture"
  "$d/fixture"
  space
  rustc "${opts[@]}" --test "$d/main.rs" -o "$d/fixture"
  "$d/fixture" --test-threads=1 --nocapture
done
