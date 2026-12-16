#!/usr/bin/env bash
# Verify one snapshot. Work trees and refs are not changed.
set -euo pipefail
mode=${1:?clean or stack}
ready=$(realpath "${2:?path to ready/}")
repos=$(realpath "${3:?directory with Core, Desktop etc. checkouts named as in bases.tsv}")
basefile=$(dirname "$(realpath "$0")")/bases.tsv
orderfile=$(dirname "$(realpath "$0")")/order.tsv
case "$mode" in clean|stack) ;; *) printf 'Unknown mode: %s\n' "$mode" >&2; exit 2;; esac
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
shopt -s nullglob
declare -A seen
while read -r repo clean stack; do
  src="$repos/$repo"
  objs=$(git -C "$src" rev-parse --path-format=absolute --git-path objects)
  git init -q --bare "$scratch/$repo"
  printf '%s\n' "$objs" > "$scratch/$repo/objects/info/alternates"
  g(){ git --git-dir="$scratch/$repo" "$@"; }
  base=$clean; if [[ "$mode" == stack ]]; then base=$stack; fi
  g read-tree "$base"
  before=$(g write-tree)
  applied=()
  while read -r id owner; do
    [[ "$repo" == "$owner" ]] || continue
    variants=("$ready/$id-"*-"$mode.patch")
    if (( ${#variants[@]} == 0 )); then variants=("$ready/$id-"*.patch); fi
    if (( ${#variants[@]} != 1 )); then printf 'Expected one patch for %s (%s)\n' "$id" "$mode" >&2; exit 3; fi
    patch=${variants[0]}
    [[ ! -v 'seen[$id]' ]]
    seen[$id]=1
    g apply --cached --check "$patch"
    g apply --cached "$patch"
    applied+=("$patch")
  done < "$orderfile"
  after=$(g write-tree)
  g diff --cached --check "$base"
  if [[ -n "${NUMSTAT_FILE:-}" ]]; then
    g diff --cached --numstat "$base" | awk -v m="$mode" -v r="$repo" '{print m "\t" r "\t" $0}' >> "$NUMSTAT_FILE"
  fi
  stat=$(g diff --cached --shortstat "$base")
  for ((i=${#applied[@]}-1;i>=0;i--)); do
    g apply --cached --reverse --check "${applied[i]}"
    g apply --cached --reverse "${applied[i]}"
  done
  [[ "$(g write-tree)" == "$before" ]]
  printf '%s %s %s -> %s -> %s; %s\n' "$mode" "$repo" "$before" "$after" "$before" "${stat# }"
  rm -rf -- "$scratch/$repo"
done < "$basefile"
expected=$(wc -l < "$orderfile")
[[ "${#seen[@]}" == "$expected" ]]
for f in "$ready/"*.patch; do
  n=${f##*/}; id=${n%%-*}
  [[ -v 'seen[$id]' ]] || { printf 'Patch missing from order.tsv: %s\n' "$n" >&2; exit 3; }
done
printf 'Verified %s logical patches.\n' "$expected"
