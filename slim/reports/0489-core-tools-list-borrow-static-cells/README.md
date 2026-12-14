# ARCH115 · Core — CLI tools list borrows static cells

Core `87af92d592c1c41f1088764ea1b9a8f2fe21c682` (tree `5af16c96882cf4f6e62562b3e755c8ae421f37c1`). Standalone patch SHA-256 `b6fd39e00ce13804bdb8de7446a75ded5f1d7a6e06eee934b46b2edba290fb30`; `crates/proteus-core/src/main.rs` only, +5/−6 production lines, no source tests changed. Git full-index strict forward/reverse, restored byte comparison and rustfmt passed. Independent of the doctor change. Applied together with the previous modules-list projection (#0475), either order produces blob `11435e1a6d10bb2a4f4bec2ab0fecca9c950c038`; source composition only.

`render_tool_list` already reads the live tool spec once and drops its schema and metadata before sorting. Keep that behavior: registration keys can differ from current names, including collisions. Moving the entire row to the table's existing borrowed/owned cell representation keeps names, descriptions and formatted source labels owned, borrows the stable diagnostic label and the dash for no timeout, and formats a present timeout exactly once. Timeout zero still renders as “0” and not the doctor's “disabled”. Sorting (current name, then source), width measurement and printing stay intact. No change to tool invocation, source identity, enabled tools, policy, API, ABI or wire formats.

## Verification

Rust 1.100.1, locked offline Cargo, single-job debug test profile (debug symbols and incremental compilation off). Two clean exports of the same SHA, identical temporary test probes, explicit recompilation of Core on each side and different test and CLI binaries. 17 binary tests per side (16 existing + one temporary) and one existing CLI-dispatch integration test passed. The local reference worker used for synthetic entry-point checks had SHA-256 `08d1dee60e557f4d60b7a8625916c701d1aa1816fa25306d327265dd8c2711a0`; it is a fixture, not release-pair verification.

502 paired table results, each rendered twice per side, involving empty through 1,024 rows, all five labels and source kinds, changed live names, name ties, Unicode and control characters, missing, zero and max-u64 timeout. Every probe returned its original name at registration, then the current name exactly once per rendering. Invoking a synthetic tool would fail. Table traces are identical (811,235 bytes). Eight real CLI launches per side returned identical status, stdout and stderr (6 successful invocations including process metadata and 2 expected errors; 5,390-byte trace includes one temporary path).

## Scope

These are requests to the test allocator during a single rendering per synthetic case, not RSS, app RAM, or elapsed-time improvements. Borrowed cells may add variant checks while rendering; the same sorted row collection is still needed. No production allocation counters or test instrumentation ship.

Every nonempty synthetic table (501/501) requested fewer transient bytes at its local peak; the empty table was unchanged. Per-row call delta was exactly 1 plus one if the timeout is absent in all 8,184 rows, 77,430 → 65,154 calls total, 81,035 fewer requested bytes across the 502 cases. Unchanged retained sizes. For 48 synthetic tools with mixed timeouts: 415 → 343 calls and 13,931 → 13,454 peak live requested bytes; with no timeouts: 464 → 368 calls and 14,061 → 13,559 bytes. Counts include the synthetic tool returning owned specs; they are not timings or production memory estimates.

Trace SHA-256: tables `9b403276d89ee11334db67d78327a1b58d4e482942871fa1fe6523aa76626161`, CLI `bc0c11f54aeb48d15634f76757a1da5adf989027d9a97167eb8f1e15d5e26b6d`. No production sources outside the single listed file changed. No full suite or release claim.
