#!/usr/bin/env bash
# Compare every pinned published patch with the accompanying checksum.
# Does not download files to disk, apply the patches, or write any ref.
set -euo pipefail
commit=$1
checksums=$2
[[ "$commit" =~ ^[0-9a-f]{40}$ ]]
commit_url="https://raw.githubusercontent.com/Qweasd123tg/proteus-modules-dot/$commit/whole-system-500/ready"
export commit_url
pair() {
  local hash=$1 name=$2 actual
  [[ "$hash" =~ ^[0-9a-f]{64}$ && "$name" =~ ^[0-9]{4}-[a-z0-9-]+\.patch$ ]] || return 2
  actual=$(curl --max-time 45 --retry 2 --retry-all-errors -fsSL "$commit_url/$name" | sha256sum | cut -d ' ' -f1)
  [[ "$actual" == "$hash" ]] || { printf 'MISMATCH %s\n' "$name" >&2; return 3; }
  printf '%s %s OK\n' "$hash" "$name"
}
export -f pair
# Force pipefail in each worker; a network error is never a valid empty patch.
awk 'NF != 2 {exit 2} {print $1; print $2}' "$checksums" | xargs -r -d '\n' -n 2 -P 6 bash -o pipefail -c 'pair "$1" "$2"' _
