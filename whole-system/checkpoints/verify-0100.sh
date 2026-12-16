#!/usr/bin/env bash
set -euo pipefail
top=${1:?Dot commit}
workspace=${2:?directory containing named repositories}
android=${3:-"$workspace/android"}
tui=${4:-"$workspace/tui"}
units=${5:-100}
tmp=$(mktemp -d /tmp/whole100-verify.XXXXXX)
trap 'rm -rf "$tmp"' EXIT
git -C "$workspace/dot" archive "$top" whole-system/ready | tar -x -C "$tmp"
cd "$tmp/whole-system/ready"
shopt -s nullglob
patches=(./*.patch)
test "${#patches[@]}" -eq "$((units + 1))"
declare -A seen
apply(){
 local name=$1 repo=$2 base=$3; shift 3
 local id path before after n
 local -a applied matches
 export GIT_INDEX_FILE="$tmp/$name.index"
 g(){ git -C "$repo" "$@"; }
 g read-tree "$base"
 before=$(g write-tree)
 applied=()
 for id in "$@"; do
   if [[ $id == 0009 ]]; then matches=(./"$id-active-slots-$name"*.patch)
   else matches=(./"$id-"*.patch); fi
   test "${#matches[@]}" -eq 1
   path=${matches[0]}
   [[ ! -v 'seen[$path]' ]]
   seen["$path"]=1
   g apply --cached --check "$PWD/$path"
   g apply --cached "$PWD/$path"
   applied+=("$path")
 done
 after=$(g write-tree)
 printf "%s | %s | %s | %s | %s\n" "$name" "$base" "$after" "${#applied[@]}" "$(g diff --cached --shortstat "$base" | xargs)"
 for ((n=${#applied[@]}-1;n>=0;n--)); do
   g apply --cached --reverse --check "$PWD/${applied[n]}"
   g apply --cached --reverse "$PWD/${applied[n]}"
 done
 test "$(g write-tree)" = "$before"
}
apply core "$workspace/core" 2887ed94c6de0b1853da2bfcf113937bfcc73945 0009 0012 0016 0017 0019 0020 0021 0022 0025 0027 0031 0034 0036 0043 0044 0051 0052 0056 0060 0069 0079 0088 0091 0097 0100
apply desktop "$workspace/desktop" afd27a07d2e1910354bd951c8930ce8ea29b929f 0001 0003 0008 0009 0013 0014 0015 0018 0023 0028 0029 0030 0032 0033 0037 0038 0039 0040 0042 0045 0046 0047 0048 0049 0050 0053 0054 0055 0057 0058 0067 0068 0074 0076 0081 0083 0089 0094 0098 0099
apply modules "$workspace/modules" f76370ec8c21d2695eb3a46be26ae40d960bb0cd 0007 0010 0026 0035 0041 0075
apply desktop-extensions "$workspace/desktop-extensions" 80417ab0cb8dd26dbea1f21d3622b93769138e01 0002 0004 0005 0006 0011 0024
apply android "$android" 5edd027852c5c4b4d620db7cbd5159cfa3df75e2 0059 0062 0063 0065 0066 0071 0072 0073 0078 0082 0085 0086 0093 0096
apply tui "$tui" b7cc2a1bac9ca7bf7f1a21b09c254a72752a9a89 0061 0064 0070 0077 0080 0084 0087 0090 0092 0095
test "${#seen[@]}" -eq "${#patches[@]}"
echo strict-forward-reverse-ok
