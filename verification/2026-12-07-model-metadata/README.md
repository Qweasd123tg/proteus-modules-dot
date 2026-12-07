# P6 regression: native model adapter capabilities and cancellation

On exact Core `c80e7a31665448ef77307c746929a233d0cf151d`, run stock `model_process` with its actual local Python subprocesses. Covers catalog-driven selection and validation, method negotiation, successful and failed model terminals, deadline, slow-consumer pressure, unpolled stream cancellation with sibling still alive, and metadata quota/estimate behavior.

All 17 tests passed. This is a complementary normal-path/negative-control suite, not the E77 catalog overlap race. Do not infer the catalog read during generation retirement always succeeds. Current production retains fail-closed checks and returns errors rather than pretending an absent catalog.

```sh
cargo test --offline --locked --jobs 1 -p proteus-core --test model_process -- --test-threads=1
```

No external provider, network tools, or installed Desktop.
