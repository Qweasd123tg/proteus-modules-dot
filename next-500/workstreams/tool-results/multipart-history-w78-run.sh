#!/usr/bin/env bash
# Usage: bash multipart-history-w78-run.sh /path/to/Proteus-core /path/to/next-500
# Run with Rust 1.100.1. Optional Cargo settings can be passed via environment.
set -euo pipefail
src="$(realpath "$1")"
dot="$(realpath "$2")"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
cd "$work"
rev=e3fe3ca4e91f1ab5b2805f1fb9e7707331b9465c
up=crates/proteus-module-protocol/src/v1
mkdir -p src/v1/history/chunks
for f in history.rs history/chunks.rs history/tests.rs history/chunks/tests.rs wire_id.rs transport_config.rs json_size.rs; do
  git -C "$src" show "$rev:$up/$f" > "src/v1/$f"
done
cp "$dot/workstreams/tool-results/multipart-history-w78-bench.rs" src/main.rs
cat > Cargo.toml <<'TOML'
[package]
name = "w78-history"
version = "0.1.0"
edition = "2024"
[dependencies]
anyhow = "=1.0.102"
serde = { version = "=1.0.228", features = ["derive"] }
serde_json = "=1.0.151"
[features]
host = []
[profile.release]
debug = 0
TOML
cat > src/lib.rs <<'RS'
extern crate self as proteus_kernel_contracts;
pub mod process_module {
    #[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
    #[serde(deny_unknown_fields)]
    pub struct ProcessComponentExportRef { pub slot: String, pub module_id: String }
    impl ProcessComponentExportRef {
        pub fn new(slot: impl Into<String>, module_id: impl Into<String>) -> Self {
            Self { slot: slot.into(), module_id: module_id.into() }
        }
    }
}
pub mod v1 {
    pub mod json_size;
    pub mod transport_config;
    pub mod wire_id;
    pub use transport_config::MAX_COMPONENT_FRAME_BYTES;
    pub use wire_id::parse_wire_id;
    pub mod history;
}
RS
export CARGO_TARGET_DIR="$work/target"
cargo test --release
cargo build --release
cp target/release/w78-history baseline
git apply --check -p3 "$dot/0188-core-receive-owned-multipart-history-rows.patch"
git apply -p3 "$dot/0188-core-receive-owned-multipart-history-rows.patch"
git apply -p3 "$dot/workstreams/tool-results/multipart-history-w78-test.patch"
cargo test --release
cargo build --release
cp target/release/w78-history candidate
echo 'scenario mode frames wire_bytes count alloc_or_realloc_bytes peak_extra_bytes receive_ns'
for i in 1 2 3; do
  order=(baseline candidate)
  if (( i % 2 == 0 )); then order=(candidate baseline); fi
  for name in "${order[@]}"; do
    echo "$name run $i"
    "./$name"
  done
done
