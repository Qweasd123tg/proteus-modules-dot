#!/usr/bin/env bash
set -euo pipefail
: "${OUT:?}" "${CARGO_TARGET_DIR:?}"
repo="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
OUT=$(realpath "$OUT")
: "${SDK:=$(find "$CARGO_TARGET_DIR/debug" -name 'libproteus_extension-98e32a3cc7ccf619.rlib' -print -quit)}"
[[ -f "$SDK" ]]
lib=(--extern "proteus_extension=$SDK")
links=()
while IFS= read -r name; do links+=(-L "dependency=$(dirname "$name")"); done < <(find "$CARGO_TARGET_DIR/debug" -type f \( -name '*.rlib' -o -name '*.rmeta' -o -name '*.so' \))
for tree;do
  name=$(basename "$tree")
  variant="$OUT/$name"
  mkdir -p "$variant"
  cp "$tree/packages/files/src/"{tree,paths}.rs "$variant/"
  cp "$repo/${HARNESS:-trace}.rs" "$variant/main.rs"
  file="$variant/tree.rs"
  cat >>"$file" <<'RUST'
pub fn open_state(project: &Project) -> Vec<(&str, Option<usize>)> {
RUST
  if grep -q 'opening_chains: HashMap' "$file"; then
      cat >>"$file" <<'RUST'
    assert!(project.opening_chains.keys().all(|path| project.expanded.contains(path)));
    let mut normalized = project.expanded.iter().map(|path| (path.as_str(), project.opening_chains.get(path).copied())).collect::<Vec<_>>();
RUST
  else
      cat >>"$file" <<'RUST'
    let mut normalized = project.expanded.iter().map(|(path, remaining)| (path.as_str(), remaining.map(usize::from))).collect::<Vec<_>>();
RUST
  fi
  cat >>"$file" <<'RUST'
    normalized.sort_unstable();
    normalized
}
RUST
  rustc --edition=2024 -O -Awarnings "${lib[@]}" "${links[@]}" "$variant/main.rs" -o "$variant/trace-bin"
  if [[ ${HARNESS:-trace} == measure ]]; then "$variant/trace-bin"; continue; fi
  "$variant/trace-bin" | sha256sum >"$variant/trace.sha256"
  cat "$variant/trace.sha256"
done
