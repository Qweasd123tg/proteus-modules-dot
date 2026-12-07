# P4: validate the V2 storage reply before SQLite retains it

Test-only proposal for Proteus Modules. Apply after the native E73 V2 cold projection witness. E73 tree `a44299a36a1b529c1292216fc91ea5d4fc2a228d` becomes `c2c87905a24a7705de1fc94a4875fb506cad04c5`. Forward application and reverse check succeeded.

**Native result: 11/11**, two new tests and nine existing projection regressions. The tests use the real SQLite first/later precommit callbacks and exact typed and JSON representations. They check the 4 MiB anchored reply limit, its one-byte overflow, a separate escaped wire-frame overflow, and the aggregate literal-byte budget. On rejection, the new Open remains pending and the previously confirmed physical receipt is unchanged. The padding comes from synthetic preserved usage, not a claim that installed donor inputs reach this exact size. Control writes, actual SDK transport, and the ordinary chat route were not exercised. Production V2 remains disabled.

Build: offline, locked staged dependency overlay (digests in receipt), opt0 test executable, feature `private-selected-worker`; run `cargo test --locked --offline -p session-storage --lib --no-default-features --features private-selected-worker advanced_projection -- --test-threads=1` on the equivalent staged tree.
