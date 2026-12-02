# Verify terminal output without Workflow Replay

Modules base: b0c70affb93bcb8cce5bfdf27e4c8a3d1f70dc88.
Result tree: 0ff274f0ffe4906567ba59fa2a85d9e87b93a2d7.
Apply with git am modules.patch; clean application matches the tested tree.

Keep the real pipe, PTY, Ctrl-C, exit-status and deadline assertions. Reopen the
saved session and verify the visible tool result, the deadline error, and exact
journal bytes. Delete the execution marker before reopening rather than after,
so a duplicate command launch would be visible. Drop the unused suite imports
left after both terminal consumers are removed. The runtime and existing test
permissions are unchanged.

Passed: cargo test --locked --offline -p proteus-reference-module --test
codex_model_resume -- terminal:: (six tests, including two unchanged
cancellation tests). Final integration test binary compiled with --no-run
after removing the unused imports. Core fixtures and test storage worker set.
