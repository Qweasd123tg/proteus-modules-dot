# P6 / PR14 and P7 / PR16: smaller execution ownership

Use the [verified Core replay](https://github.com/Qweasd123tg/proteus-modules-dot/tree/25e35e79b119f4adb7b7bf3cb9d39f08c6b039ab/verification/core-source-replay-2026-12-07)
and its [PR17 follow-up](https://github.com/Qweasd123tg/proteus-modules-dot/tree/d836ebe46b0c92cf0f847be787f1bfafd6288b95/p8-applications/pr17-shared-session-read-address)
to obtain base tree `8271e6da61c413bea6e78b948480b524de7928eb`.
Then apply these two independent patches (either order). The native combined
Core libtest used tree `91cfc67c8df4f1a4de497ee5334f334363d4ac31`.

- **P6:** The asynchronously spawned model pump retains only the selected model
  or its missing-model error, not the execution's tool registry, hooks, policy,
  approval transport and scope. The model retains its own required binding.
  Normal BoundModel bindings may themselves share the same services.
  The separate ownership test lets a pending Model start, releases the
  ExecutionContext, and checks the unused policy is released while the cursor
  remains active. Another test confirms a missing model still accepts start and
  reports an error only as the terminal item. This is a narrow rebase of the
  earlier P3 capture direction, not a new transport/queue or RAM benchmark.
- **P7:** A ready pooled result addressed to a validated collaboration owner
  is protected until its monitor checks it. Derive that invariant from the
  resolved target instead of storing and reading a separate boolean from the
  same input. Ordinary results still obey the existing cap and ready eviction;
  active work remains protected. Admission, permissions, timeouts and wire
  semantics are unchanged.

See `native.json` and `native-results.log`. Build the pinned Core libtest with
`cargo test --offline --locked --jobs 1 -p proteus-core --lib --no-run`, then run
the listed test filters in that binary with `--test-threads=1`. No Desktop,
live provider, cross-repository Portable, artifact service or full stages signed off.
