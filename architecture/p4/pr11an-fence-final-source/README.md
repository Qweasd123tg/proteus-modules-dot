# P4 / PR11an: Verify the final source under the stock writer fence

Modules entry tree `514a470985cd13473e3a8b7d5d915c087f1f8f01`, result `568d7ce4d792e5a2c38f9737542ee2759615bdf6`. The same patch also applies to the exact AE example tree `ebaf24f1ee9952135923f6d140a7a376bb86fe10`; native tests were run on the coordinated Modules tree above only.

After the old owner releases its writer, the private converter can take the **same physical lock** that the normal writer uses. Under that lock it checks the persisted generation, canonical session identity, and logical journal end. The verifier reads the actual records through the stock validation and fingerprinting path without cached prefix hints, and compares both revision coordinates and the digest to the staged snapshot. JSONL must also end at the last complete record. The transient snapshot ID and the SQLite database file hash are not logical cutoffs.

The verifier returns the lock guard. The future converter must retain it through the durable publication decision. This patch does not publish a marker, install the selected route, certify separately stored attachments, or change normal opens, releases, HTTP, or the storage wire protocol.

## Reproduce

On the entry Modules tree:

```sh
git apply --check /path/to/01-verify-final-source.patch
git apply /path/to/01-verify-final-source.patch
cargo test --locked -p session-storage --lib service::handoff::tests::released_writer_source_is_verified_under_the_stock_slot_lock -- --exact
cargo test --locked -p session-storage --lib tests::ownership::independent_writer_handles_share_lease_until_last_release -- --exact
cargo test --locked -p session-storage --lib tests::metadata::committed_snapshot_head_survives_writer_release_and_direct_reopen -- --exact
```

For the development series, use the previously coordinated Core source tree and Cargo lock recorded in [the native receipt](checks/native-check.json), not a new dependency resolution. The first test uses both real local JSONL and SQLite stores with two synthetic messages and stock writer release. It checks the returned guard actually holds the OS lock, compares the reopened messages exactly, and observes the lock become available after dropping the guard.
