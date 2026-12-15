#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ../.proteus-toolchain/env
tmp=$(mktemp -d /tmp/arch167-native.XXXXXX)
trap 'test "${tmp#/tmp/arch167-native.}" != "$tmp" && rm -rf -- "$tmp"' EXIT
export TMPDIR="$tmp"
# Owned warm dependency index. Original crate fingerprint pins the direct
# serde pair; use it read-only and never run Cargo or restore heavy rlibs.
extern=$(realpath "$(cat ../arch154-core/tmpdir)/extern")
warm=$(realpath ../arch137-core/target/debug/build)
mapfile -t deps < <(python3 -B - "$warm" <<'PY'
from pathlib import Path
import json,sys
root=Path(sys.argv[1])
fingerprint=root/'proteus-contracts/694af113cbe4489f/fingerprint/lib-proteus_contracts.json'
expected={name:fp for _,name,_,fp in json.loads(fingerprint.read_text())['deps']
          if name in ('serde','serde_json')}
assert len(expected)==2,expected
for name in ('serde','serde_json'):
    matches=[p for p in (root/name).glob('*/fingerprint/lib-'+name)
             if int.from_bytes(bytes.fromhex(p.read_text()),'little')==expected[name]]
    assert len(matches)==1,(name,matches)
    path=matches[0].parent.parent
    lib=path/'out'/f'lib{name}-{path.name}.rlib'
    assert lib.is_file(),lib
    print(f'{name}={lib}')
PY
)
test "${#deps[@]}" -eq 2
args=(-L "dependency=$extern" --extern "${deps[0]}" --extern "${deps[1]}"
      --edition=2024 -C opt-level=1 -C strip=symbols --remap-path-prefix="$tmp"=/arch167)
cp probe.rs "$tmp"
rustc --version
sha256sum -- "${deps[0]#serde=}" "${deps[1]#serde_json=}" | cut -d ' ' -f1
for label; do
    test "$(df -Pm "$tmp" | awk 'END {print $4}')" -ge 480
    variant="$label"
    case "$label" in negative*) variant=chosen;; esac
    cp "$variant"/{edges,mermaid,helpers,topology,tool_source}.rs "$tmp"
    case "$label" in
       negative-labels)
         sed -i 's/edges\.dedup();/edges.dedup_by(|l,r| l.from==r.from \&\& l.to==r.to \&\& l.kind==r.kind);/' "$tmp/edges.rs";;
       negative-order)
         sed -i 's/\&left.kind)/\&left.kind, \&left.label)/;s/\&right.kind))/\&right.kind, \&right.label))/' "$tmp/edges.rs";;
    esac
    rustc "${args[@]}" -o "$tmp/probe" "$tmp/probe.rs" >"$label.compiler" 2>&1
    case "$label" in
       negative*)
         if "$tmp/probe" >/dev/null 2>"$label.result"; then exit 1; fi
         grep -F 'stable complete edge comparison failed' "$label.result"
         rm -- "$tmp/probe"
         continue;;
    esac
    "$tmp/probe" 2>"$label.result" | sha256sum | cut -d' ' -f1 >"$label.wire"
    rm -- "$tmp/probe"
    rustc "${args[@]}" --test -o "$tmp/tests" "$tmp/probe.rs" >"$label.test-compiler" 2>&1
    "$tmp/tests" --test-threads=1 >"$label.tests"
    rm -- "$tmp/tests"
    printf '%s: ' "$label"
    cat "$label.result" "$label.wire"
    grep '^test result:' "$label.tests"
done
