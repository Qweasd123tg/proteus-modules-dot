#!/usr/bin/env bash
set -euo pipefail
top=${1:?Dot commit}
workspace=${2:-"$PWD"}
tmp=$(mktemp -d /tmp/whole100-verify50.XXXXXX)
trap 'rm -rf "$tmp"' EXIT
git -C "$workspace/dot" archive "$top" whole-system/ready | tar -x -C "$tmp"
cd "$tmp/whole-system/ready"
echo "Source patch count: $(find . -maxdepth 1 -name '*.patch' | wc -l)"
test "$(find . -maxdepth 1 -name '*.patch' | wc -l)" -eq 51
apply(){
 local repo=$1 base=$2; shift 2
 local args=("$@") before id f n prefix
 export GIT_INDEX_FILE="$tmp/$repo.index"
 g(){ git -C "$workspace/$repo" "$@"; }
 g read-tree "$base"
 before=$(g write-tree)
 for id in "${args[@]}"; do
   prefix=$id
   if [[ $id = 0009 ]]; then prefix="$id-active-slots-$repo"; fi
   f=( "$PWD"/"$prefix"*.patch ); test "${#f[@]}" = 1
   g apply --cached --check "${f[0]}"
   g apply --cached "${f[0]}"
 done
 printf '%s | %s | %s | %s | %s | %s\n' "$repo" "$base" "$before" "$(g write-tree)" "${args[*]}" "$(g diff --cached --shortstat "$base" | xargs)"
 for ((n=${#args[@]}-1;n>=0;n--)); do
   prefix="${args[n]}"
   if [[ $prefix = 0009 ]]; then prefix="$prefix-active-slots-$repo"; fi
   f=( "$PWD"/"$prefix"*.patch )
   g apply --cached --reverse "${f[0]}"
 done
 test "$(g write-tree)" = "$before"
}
apply core 2887ed94c6de0b1853da2bfcf113937bfcc73945 0009 0012 0016 0017 0019 0020 0021 0022 0025 0027 0031 0034 0036 0043 0044
apply desktop afd27a07d2e1910354bd951c8930ce8ea29b929f 0001 0003 0008 0009 0013 0014 0015 0018 0023 0028 0029 0030 0032 0033 0037 0038 0039 0040 0042 0045 0046 0047 0048 0049 0050
apply modules f76370ec8c21d2695eb3a46be26ae40d960bb0cd 0007 0010 0026 0035 0041
apply desktop-extensions 80417ab0cb8dd26dbea1f21d3622b93769138e01 0002 0004 0005 0006 0011 0024
echo strict-forward-reverse-ok
