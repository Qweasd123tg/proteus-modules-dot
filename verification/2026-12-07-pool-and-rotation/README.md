# P7 / PR16: pool and session-rotation regressions with PR15 guard

Exact composed Core `c80e7a31665448ef77307c746929a233d0cf151d`. This includes the existing cancellation/reuse work and PR15 late-history publication guard. See [binary hashes](inputs.json). The real CLI and test harness are from the same Cargo operation, with local reference and JSONL worker fixtures.

[All 25 process-agent pool tests passed](all-native.log). In particular, a busy command prevents rotating the session, idle rotation keeps the same process but changes the logical session, old history is untouched, and a pending request is canceled on shutdown without persisting it. The focused three commands were run individually as well, but are not counted in addition. No change to published production source in this verification packet, no Desktop or main merge.

```sh
cargo test --offline --locked --jobs 1 -p proteus-core --test process_agent_pool -- --test-threads=1
```

Bind `PROTEUS_TEST_REFERENCE_MODULE` and `PROTEUS_TEST_SESSION_STORAGE_MODULE` to the native test fixtures. For a direct harness invocation also bind the matching Core CLI with `PROTEUS_TEST_BINARY`.
