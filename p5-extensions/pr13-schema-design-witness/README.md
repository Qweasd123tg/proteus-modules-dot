# P5 / PR13: private configuration read fence (standalone witness)

This test-only Rust file models a single private namespace for a synthetic
display preference. It is not a product or SDK change and is not linked into
Core, Modules, or Desktop. No callback, protocol method, shell, tool, grant,
session/history access, or provider credential handling is added.

The two operations under test are binding an already admitted
(workspace, implementation, schema name, schema version), and reading that
namespace from a single coherent snapshot. The handle also pins a schema
generation. A successful read returns the revision and typed preference from
that snapshot; a mismatch returns no value. A same-schema edit moves the
revision but leaves the handle valid. A migration moves the schema generation,
so an older reader cannot use its handle on the new snapshot. Reusing a version
label must not revive a handle for a previous generation. Different private
owners, workspaces, and schema names cannot bind or read each other's state.

Snapshot construction and admitted bindings are fixtures, not authority.
Production integration would need the already-verified installation owner and
scope, and an atomic read of persisted generation/revision and payload. The
fixture does not establish an installation proof, implement migration, test
disk/IPC/restart behavior, enforce quota, check CAS/receipts, or claim
linearization against a concurrent production actor. It does not cover
contract-owned shared state.

## Why the existing version and lease are not reused

- Core `339d1582ac9b197b5c83e000545daf628b0e1bef`,
  `crates/proteus-module-protocol/src/binding.rs:11–45`: the selected export's
  slot, implementation, and wire contract version are not a data-schema binding.
- Same Core, `crates/proteus-contracts/src/contracts/session_storage.rs:55–68,
  105–112, 199–204, 307–330`: session locator, journal revision, writer
  generation, and document etag have other owners and duties.
- Modules `storage/session-storage/src/service.rs:284–306,357–373`
  (Git blob `12da4c4bab937efeb7341dee5ceed16a6c302933`): the existing
  metadata reader resolves a session plus key; the existing writer checks a
  session writer lease. Neither operation supplies a private schema handle.
  The actual worker's receipt regression is complementary, not a schema fence.

## Run

```sh
rustfmt --edition 2024 --check private_namespace_schema.rs
rustc --edition=2024 --test -Dwarnings private_namespace_schema.rs -o /tmp/pr13-schema-witness
/tmp/pr13-schema-witness --test-threads=1
```

Verified with Rust 1.95.0: four tests passed. Three one-change mutants were also
detected: ignoring generation on read, ignoring version on bind, and ignoring
owner on read. See `test-results.txt` and `negative-controls.txt`.
