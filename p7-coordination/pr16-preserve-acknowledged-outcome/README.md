# P7 / PR-16: a presentation failure does not erase a settled turn

The journal's acknowledged result is the source of truth. A subsequent failure to publish the history snapshot is reported as a diagnostic without replacing the response. The same projection error still surfaces through history. This patch does not retry or change the journal, modify the public wire format, or conceal an error committing the turn.

Core stack: tested over tree `7fd973a860a240ea1d32d94397633c4b88819f15` (the existing deferred-close and settled-ACP fixes). Apply `0001-preserve-outcome.patch`. For a negative control on the same base instead apply only `0000-presentation-fault-witness.patch`.

The native libtest used the existing local reference and SessionStorage executables pinned in outcomes.json. Run the exact tests with those fixtures available in the standard integration-test environment:

```sh
cargo test -p proteus-core --lib app_server::runs::tests::acknowledged_turn_result_survives_presentation_failure -- --exact
cargo test -p proteus-core --lib app_server::read_model::tests::history_recovery_does_not_hide_corrupt_canonical_source -- --exact
```

Before: one expected failure after an acknowledged successful journal settlement. After: both tests pass, including one canonical success, one output event, a readable diagnostic, and a truthful history error. The injected failure is local and read-only after the write acknowledgment. No Desktop window, physical crash, full suite or Portable build was run.
