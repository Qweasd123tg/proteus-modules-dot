# Verify exhausted SSE retry budget without Workflow Replay

Modules base: b0c70affb93bcb8cce5bfdf27e4c8a3d1f70dc88.
Result tree: 8c62773043167b5f851424a79d2d196a8b97c5d0.
Apply with git am modules.patch; a clean application reproduced the same tree.

The inert loopback fixture still checks the original request, exactly two
retries, persistence of completed commentary only, three typed stream
disconnections and the Error settlement. Opening the saved session after
shutting down the live runtime preserves the visible progress and exact
journal bytes. The case involving a real shell effect is not changed.

Passed: cargo test --locked --offline -p proteus-reference-module --test
codex_model_resume -- accepted_sse_disconnect_stops_after_configured_retry_budget,
with Core fixtures and the existing storage worker configured.
