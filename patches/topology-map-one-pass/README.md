# Render the topology map without intermediate alternative lists

Core base `1e1c496c7ae067bdcf61ea82ac1e6401d07386eb`.

The plain-text topology renderer now shares one stable ordering across its two
slot sections. Instead of collecting matching modules, cloning names into a
second vector and recounting, it writes the first four eligible identifiers
directly and counts the rest during the same scan. The CLI and HTTP continue
using the same renderer, same ordering on ties, duplicate identifier behavior,
source lookups and eligibility. The public snapshot and other formats stay intact.

Apply with `git apply --check core.patch && git apply core.patch`.
Native: `python scripts/test.py -p proteus-core --lib` with the ordinary
reference and session-store fixtures (819 passed, 3 ignored). This covers
the real HTTP topology-map route and a stable-order/alternatives fixture.

Optional differential: place `compare.rs` in `src/main.rs` of a scratch Rust
2024 crate with a path dependency on this Core revision's
`crates/proteus-contracts`. Put the old and new exact `map.rs` and
`helpers.rs` under `src/old` and `src/new`; in each directory add a `mod.rs`
with `mod helpers; mod map; pub use self::map::render_topology_map;`.
`cargo run --offline` compared 360 whole rendered strings byte-for-byte. No latency/RSS claim.
