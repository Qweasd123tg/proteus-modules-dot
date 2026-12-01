# Extensions: SDK owns serialization for Model, Mode and Terminal

Extensions base `0e23516704766f4eeed6b881172f91ef7ebafec7`.

The three widgets use `proteus_extension::{Value, json}`; they do not call
serde_json directly. Delete three unused direct Cargo edges and their lockfile
entries. The SDK still owns the same serde_json version and preserve_order
feature. This is dependency ownership cleanup, not removing JSON from builds.
No Rust source, widget contract, settings, terminal behavior or SDK API changed.

Apply with `git apply --check extensions.patch && git apply extensions.patch`.
`cargo test --locked -p extension-model -p extension-mode -p extension-terminal`:
21 tests. `cargo tree --locked --edges normal --depth 1 -p extension-<name>`
confirms the removed edges; reverse feature tree still shows preserve_order.
Built a full bundle and checked 265 protocol messages. The three changed widgets
produced 40 identical decoded messages against the stock-source binaries.
Mode and Terminal binaries themselves matched SHA-256; Model differed. No
full-bundle byte equality, latency, or RSS claim.
