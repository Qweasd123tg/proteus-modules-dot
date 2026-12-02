# Direct Codex tools without Workflow Replay

Modules base: .
Result tree: .

Apply with git am modules.patch. Verified in a separate clean checkout.
Applies alongside #1256–#1258 (each independent patch passed apply check).

The existing native Codex fixture still checks the exposed tool catalog, the
real write_file execution and delivery of its result to the model, and session
continuation across processes. For cold opening, check two distinct persisted
turns and exactly one successful saved tool row. Remove the fixture output
before opening the session, then verify the journal is unchanged and the file
is not recreated. No runtime code or permission checks change.

Validation: cargo test --locked --offline -p proteus-reference-module --test
codex_model_resume -- direct_tool_surface (with existing storage worker and
Core fixtures configured). Two scenarios and one subprocess entry passed.
