#!/bin/sh
# Run with the local Modules clone as argument and rustc 1.95.0 on PATH.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd); repo=$1
sha=34051698018278e1601defaf248d81fecbdf92c1
file=model/model-pack/src/adapters/anthropic/sanitize.rs
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/work/$(dirname "$file")"
git -C "$repo" show "$sha:$file" > "$tmp/baseline.rs"
cp "$tmp/baseline.rs" "$tmp/work/$file"
cp "$here/probe.rs" "$tmp/probe.rs"
(cd "$tmp/work"; git apply --check "$here/source.patch"; git apply "$here/source.patch"; git apply --reverse --check "$here/source.patch"; rustfmt --check --edition 2024 "$file")
(cd "$tmp"; rustc --edition=2024 -Dwarnings -O probe.rs -o probe; ./probe)
