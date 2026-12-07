# P5 / PR-13: retired owner is denied before receipt lookup

Patch for the existing **standalone Rust SQLite epoch-state fixture** only. Base
`src/epoch_store.rs` SHA-256:
`77c0a466a0d99d00fc820b00d78692767fba2230ab343b25b500296004e3786d`.
No Core, Modules, SDK/wire, config/default, or permission changes. There is
no product state migration: format 2 refers only to this fixture, and the opener
rejects format 1 instead of silently upgrading it.

The trusted fixture installer sets a tombstone only for the exact approved owner and
epoch. Retirement and ordinary CAS share SQLite's immediate write transaction. An
inactive owner is rejected before the receipt query, and cannot be revived by
rotation or provisioning in the same file. Old state and receipts are retained,
not erased. Positive replacement uses a different synthetic immutable owner ID
at the same export alias and a fresh file; the fixture is not an installation
registry and does not claim alias resolution or same-file reuse.

**Native result:** 3 parent tests and 1 fresh test process passed. Two parent
tests preserve the original epoch/CAS and quota behavior. The new test used a
held lease, the exact previous operation, and a new operation with the current
revision. A connection-local shadow of the receipt table forces any receipt
query to fail, but both writes returned the typed owner refusal instead.
A wrong owner/epoch could not retire the row. Retirement, rejected retries, and
reopening preserved the original receipt and left the already-retired file
unchanged after the tombstone commit. A separately started process reopened both
files, refused to issue a lease for the retired owner, and committed and replayed
one operation against the newly provisioned owner.

**Verification:** forward apply + exact byte comparison; reverse apply + exact
base comparison; rustfmt. The run compiled only the fixture using existing
pinned rusqlite 0.41.0 with bundled SQLite and tempfile 3.27.0 artifacts via
`rustc --test`. No Cargo workspace application build, model, shell tool,
network, or user data. See [native.json](native.json) and [native-tests.log](native-tests.log).

To apply in a copy of the included standalone fixture and repeat with Cargo:

```sh
sha256sum -c SHA256SUMS
cp -a base fixture
( cd fixture &&
  git apply ../0001-tombstone-retired-owner-before-receipts.patch &&
  cargo test -- --nocapture )
```

The ignored helper in the parent runner is run explicitly by the test in the new
process and has its own passing receipt. Runtime issuance or uninstall in
Proteus, an adversarial filesystem, migration, and crash/power-loss behavior
remain outside this witness.
