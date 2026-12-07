# P4 / PR11ar: Reopen the exact AP writer result in a fresh Core

The first native Core process opens the AP base and writes one selected turn. Its test-only receipt records the new writable scope, log and generation alongside the immutable imported identity and seal. The independent controller retains that receipt by hash, compares it to the writer's actual closed state, and copies the database under the existing OS lock. Only the separate copy is checkpointed. The controller compares every row and BLOB in the normalized and WAL-aware copies, including the owner and terminal digest.

The second Core process verifies the original AP base and independently expected first-owner receipt again, then opens the exact same selected binding from the normalized closed copy. It reads the four canonical messages twice, checks the last turn and preserved usage prefix, and does not acquire a writer, dispatch a workflow or call a model. It imports once. Original writable SQLite and the independent closed image are unchanged by observation.

Core patch entry: AQ tree `2d363e2ee5d0e9eb622c0475d6b109b1d2f6f2fe`. Result: `33941cf6c6fc8b0dfdb27110af0c9a9e33769955`. The thin test scaffolding is not an ordinary CLI startup path, profile continuity across the real Desktop lifecycle, or production cutover. The read side uses an instrumented private profile without admissions. No marker, public protocol or user data changed.

## Reproduction boundary

Use the same native Core compile cfg and exact coordinated AP RecordStore dependency as AQ. Run the AQ ignored first-send test, this time from the AR Core tree, retaining the result receipt and exact closed destination. From the parent controller, provide `PROTEUS_TEST_AP_FIRST_OWNER_RECEIPT` and its independently retained `PROTEUS_TEST_AP_FIRST_OWNER_SHA256` alongside the preserved AP input, known base/seed/history pins, and exact normalized journal inputs used by AJ. Run:

```sh
cargo test --locked -p proteus-core --lib --features private-conversation \
  app_server::http::tests::migrated_text::socket::paired_process::replace_reopen::append_reopen::fresh_selected_core_reads_ap_append_without_dispatch -- --exact --ignored
```

The test cfg is not a Cargo feature; use the same libtest-only compiler wrapper as AQ. See [native result](checks/native-cold.json).
