# Delete the Workflow Replay engine from Core

Core base: ae63596b58bdf19dd676a1d495e933e90d22a9e0.
Tested result tree: 441b9e3f3ae926cc5d2028a3fdda51bad683e2cf.

Apply using git am core.patch. Both commits applied to a clean checkout of the
exact base and the final tree matched byte for byte.

The base has already retired the CLI dispatch. This series deletes the engine,
its fixtures and exports instead of retaining an inactive feature. Across
source, tests and docs: 7,629 deletions and 81 additions. SessionStore, cold
opening, journal projection, prompt diagnostics and policy remain. The
restricted-profile fixture still uses its original grants and sandbox; it now
checks the saved result instead of executing Workflow Replay.

Validation: cargo test --locked --offline -p proteus-core --no-fail-fast
--lib --bin proteus --test execution_boundary --test module_swap, with the
existing module fixtures configured: 863 passed, 3 ignored. The CLI suite
checks that the removed command cannot fall through to inference. The cloud
runner could not complete the separate restricted-profile scenario because
its component could not start. Do not count it as a pass.

This is the Core portion, not a complete integration or release. Remaining
Modules tests referencing the removed Rust API must be migrated before repinning
Modules to this Core. The current Desktop portable smoke already exercises
cold resume and continuation; its release pins still need coordinated updates
once Modules is ready. No shipped binary/archive or RAM savings are asserted.
