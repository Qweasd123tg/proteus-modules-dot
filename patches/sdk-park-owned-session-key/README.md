# Extensions SDK: park the session ID by ownership

Extensions base `0e23516704766f4eeed6b881172f91ef7ebafec7`.

The host already moves the old session state when switching windows. It cloned
the ID just before discarding the owned original. Now it moves the previous
ID into the same parked entry, then mounts the target state. Same-session
no-op, absence of a session, fresh snapshots, pruning and protocol are
unchanged. Window routes still keep their own addresses.

Apply with `git apply --check extensions.patch` then `git apply extensions.patch`.
Native SDK: `cargo test --locked -p proteus-extension`, 82 tests and one doctest.
The new test compares the original ID and state buffer pointers with the parked
and remounted session. All 375 workspace tests passed with the separate #1126
Mermaid test repair; that is not a claim about the unpatched Mermaid fixture.

With separately packaged Git binaries built via `python package.py --package git`,
73 existing wire frames and 3 focused raw two-window frames matched:
`timeout 25 python verify-two-windows.py TESTS_DIR OLD_GIT_DIR NEW_GIT_DIR`.
No app timing or memory benchmark.
