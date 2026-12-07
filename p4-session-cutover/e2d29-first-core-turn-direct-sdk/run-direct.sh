#!/usr/bin/env bash
set -euo pipefail
[[ $# == 4 || $# == 5 ]] || { echo 'usage: run-direct.sh CORE_LIBTEST MODULES_LIBTEST REFERENCE_WORKER LEGACY_STORAGE_WORKER [genesis|progress]' >&2; exit 2; }
core="$(realpath "$1")"; sdk="$(realpath "$2")"; ref="$(realpath "$3")"; legacy="$(realpath "$4")"
pin=$(sha256sum "$sdk" | cut -d' ' -f1)
mode=${5:-genesis}
[[ "$mode" == genesis || "$mode" == progress ]] || exit 2
testname="app_server::http::tests::migrated_text::selected_sdk::e2d27_ordinary_send_persists_through_selected_sdk_worker"
bash -c '
umask 077
set -euo pipefail
tmp=$(mktemp -d /tmp/proteus-e2d27-run.XXXXXXXX)
modeargs=()
if [[ "$7" == genesis ]]; then modeargs=(PROTEUS_E2D29_GENESIS=1); fi
for backend in jsonl sqlite; do
 b="$tmp/$backend"
 mkdir -p "$b/home" "$b/temp" "$b/control"
 printf "\n=== %s ===\n" "$backend"
 (
 cd "$b"
 timeout 90 env -i HOME="$b/home" TMPDIR="$b/temp" PATH=/usr/bin:/bin    PROTEUS_E2D27_CONTROL="$b/control" PROTEUS_TEST_E2D4_BACKEND="$backend" "${modeargs[@]}"    PROTEUS_E2D27_SDK_BIN="$2" PROTEUS_E2D27_SDK_SHA256="$3"    PROTEUS_TEST_REFERENCE_MODULE="$4" PROTEUS_TEST_SESSION_STORAGE_MODULE="$5"    "$1" --ignored --exact "$6" --nocapture --test-threads=1
 )
done
printf "\nRetained synthetic evidence: %s\n" "$tmp"
' bash "$core" "$sdk" "$pin" "$ref" "$legacy" "$testname" "$mode"
