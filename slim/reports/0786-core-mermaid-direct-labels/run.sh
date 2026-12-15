#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ../.proteus-toolchain/env
tmp=$(mktemp -d /tmp/arch166-native.XXXXXX)
trap 'test "${tmp#/tmp/arch166-native.}" != "$tmp" && rm -rf -- "$tmp"' EXIT
export TMPDIR="$tmp"
cp probe.rs "$tmp"
rustc --version
for variant; do
    test "$(df -Pm "$tmp" | awk 'END {print $4}')" -ge 470
    slice="$variant"
    if [ "$variant" = negative ]; then
        slice=chosen
    fi
    cp "$slice"/{mermaid,helpers}.rs "$tmp"
    cfg=()
    case "$variant" in
        *chosen|negative) cfg=(--cfg candidate);;
    esac
    if [ "$variant" = negative ]; then
        sed -i 's/parts\.iter()/parts.iter().take(1)/' "$tmp/mermaid.rs"
    fi
    rustc --edition=2024 -C opt-level=1 -C strip=symbols "${cfg[@]}" -o "$tmp/probe" "$tmp/probe.rs" >"$variant.compiler" 2>&1
    if [ "$variant" = negative ]; then
        if "$tmp/probe" >/dev/null 2>"$variant.result"; then
            exit 1
        fi
        grep -F 'complete label must use encoding decision for all parts' "$variant.result"
        continue
    fi
    "$tmp/probe" 2>"$variant.alloc" | sha256sum | cut -d' ' -f1 >"$variant.wire"
    rm -- "$tmp/probe"
    rustc --edition=2024 --test -C opt-level=1 -C strip=symbols "${cfg[@]}" -o "$tmp/tests" "$tmp/probe.rs" >"$variant.test-compiler" 2>&1
    "$tmp/tests" --test-threads=1 >"$variant.tests"
    rm -- "$tmp/tests"
    printf '%s: ' "$variant"
    cat "$variant.wire"
    grep '^test result:' "$variant.tests"
done
