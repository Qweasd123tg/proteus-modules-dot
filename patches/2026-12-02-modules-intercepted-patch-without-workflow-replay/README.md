# Verify intercepted patches without Workflow Replay

Target: Proteus-harness/Proteus-modules at `b0c70affb93bcb8cce5bfdf27e4c8a3d1f70dc88`.
Result tree: `759001131736c9f0be41adfa1ccd5bc5d4460519`.

Apply with `git am modules.patch`. A clean application produced the same tree.
Compatible with the independent migrations #1256 and #1257 (apply checks passed).

The existing tests still run the real fixture workflow and check the original
model call, effective patch, and allow/ask/deny/unavailable branches. They now
verify that the successful turn owns exactly one matching persisted tool result
and that opening the saved chat leaves the journal bytes intact. The temporary
target is removed before reopening, so an accidental repeated patch would be
observable. The live execution and approval policy are unchanged. This covers
saved-history behavior, not deterministic workflow re-execution.

Validation: `cargo test --locked --offline -p proteus-reference-module --test codex_model_resume -- patch_interception`
with the existing test storage worker and Core fixtures configured.
Two tests passed, covering six cases. No performance or portable-build claim.
