#!/usr/bin/env bash
set -euo pipefail
src=$(realpath "$1")
cd "$(dirname "$0")";source flags.sh
d=$(mktemp -d);trap 'rm -rf -- "$d"' EXIT
python3 make.py "$src" "$d"
for s in source widget_action;do cp "$d/$s.rs" "$d/$s.original";done
exact=125582b8e9301c121dcfcc64c381495a5c5b885982506a6afc21237d27891282
for m in $(python3 mutate.py list);do
  for s in source widget_action;do cp "$d/$s.original" "$d/$s.rs";done
  python3 mutate.py "$m" "$d"
  test "$(df -Pm "$d" | awk 'NR==2{print $4}')" -ge "${PROTEUS_MIN_TMP_MIB:-315}"
  rustc "${opts[@]}" --test "$d/main.rs" -o "$d/fixture" 2>"$d/compile.log" || { cat "$d/compile.log";exit 1; }
  rc=0
  "$d/fixture" --test-threads=1 --nocapture >"$d/result.log" 2>&1 || rc=$?
  test "$rc" -ne 0 || ! grep -Fq "$exact" "$d/result.log"
  printf '%s compiled, status=%s, digest_changed=%s\n' "$m" "$rc" "$(if grep -Fq "$exact" "$d/result.log";then echo no;else echo yes;fi)"
done
