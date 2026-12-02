# Check interrupted Codex turns without Workflow Replay

Modules base: b0c70affb93bcb8cce5bfdf27e4c8a3d1f70dc88.
Result tree: eedeb36e6315918155219f1f85d4d9bf350c5c37.
Apply with git am modules.patch; a clean application reproduced the tested tree.

The existing tests cover external cancel, timeout and approval transport failure
after a committed tool result. They already run real warm and cold execution,
check the next model request, and distinguish the durable result from the
prompt-only aborted marker. This patch replaces Replay with assertions that
the same interrupted turn remains in history, a separate turn succeeds, and
cold reading changes neither journal bytes nor the fixture files.
Runtime, isolation, and all existing fixture permissions are unchanged.

Passed: cargo test --locked --offline -p proteus-reference-module --test
codex_model_resume -- interruption_recovery on Linux, with Core fixtures
and the test storage worker set. Three scenarios and one subprocess entry.
