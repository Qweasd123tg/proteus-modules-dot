# Core module SDK: remove an unused direct dependency on serde

Core base `1e1c496c7ae067bdcf61ea82ac1e6401d07386eb`.

No SDK code references serde directly. Remove the unused Cargo manifest and
lockfile edge; retain serde_json, Contracts and Protocol. Cargo's default-host
and worker-only trees both keep the same transitive serde version. No Rust
source, public API, protocol format, limits or defaults change.

Apply with `git apply --check core.patch && git apply core.patch`.
Verified `cargo test --locked -p proteus-module-sdk --lib` with defaults and
with `--no-default-features` (two tests per mode), and
`cargo test --locked -p proteus-module-sdk --test transport_process` with the
SDK's synthetic subprocess round trips. No latency/RSS claim.
