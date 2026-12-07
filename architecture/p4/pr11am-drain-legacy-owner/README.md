# P4 / PR11am: Confirm release by the legacy session owner

**Apply after PR11al:** Core tree `43a4bfe1d0ef7eb6acd9fbaad8bec0b186d06cb7`. Result tree: `83618f00ac170afd0cad59ff0e9238b831fdf023`.

The private legacy owner can close run admission, request cancellation, wait for positive settlement plus attachment preparation, wait behind an already-admitted settings write, then retire its own storage writer with a single absolute deadline. Retirement runs under the same ownership guard used by writes. The existing storage protocol must answer `ReleaseWriter → Done` before the owner reports the generation of its released writer. The old local handle cannot acquire a replacement writer. Normal `shutdown` and public HTTP and storage contracts retain their previous behavior.

This verifies **one legacy owner**, not exclusive access to the slot. The module can share a physical slot lock among multiple writer tokens. A lost or expired acknowledgment is not success, and this is not a stock launch or data-path switch.

## Apply and verify

On the exact PR11al Core tree:

```sh
git apply --check /path/to/01-drain-legacy-owner.patch
git apply /path/to/01-drain-legacy-owner.patch
cargo test --locked -p proteus-core --lib --features private-conversation \
  app_server::ownership_tests::legacy_owner_drains_and_releases_committed_source -- --exact
cargo test --locked -p proteus-core --lib --features private-conversation \
  app_server::runs::tests::handoff_waits_for_run_settlement_and_attachment_admission -- --exact
cargo test --locked -p proteus-core --lib --features private-conversation \
  app_server::runs::tests::shutdown_closes_admission_while_send_waits_for_finalization -- --exact
```

Use the ordinary Modules session-storage and Core Reference test binaries via `PROTEUS_TEST_SESSION_STORAGE_MODULE` and `PROTEUS_TEST_REFERENCE_MODULE`. The isolated offline witness additionally uses the prior pinned Cargo dependency overlay and test cfg; that overlay does not modify any participating Core source, and the reported binary is a Core libtest, not the normal product command. The positive release test reads the same old journal through the stock storage module and compares source identity, revision and content hash. The attachment test registers a synthetic pending run, then confirms settlement before releasing its admission mutex. None of these scenarios writes user state.

See [native checks](checks/native-check.json) and [next acceptance gate](next-fence.md).
