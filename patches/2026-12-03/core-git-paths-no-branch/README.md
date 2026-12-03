# Core: do not compare branches for the Files path poll

Base: Proteus-harness/Proteus-core `58ccd1f3a261ae2a01167a0a4b6d0ac8cf2052a9`.
Result tree: `0fc5f778cf6d3341f4300f2cf5df341c307082f8`.

Apply from the Core repository: `git am /path/to/core.patch`.

- Remove the request for porcelain branch headers from `GET /workspace/changes/paths`. Files consumes only per-path changes; Core used to request branch metadata and then discard it.
- Keep one parser for all status results. Detailed changes, the badge summary and internal scans still request branch headers. Worktree preflight, command environment, pathspec, handling of renames and output limits stay in place. At the output byte cap file records no longer share the budget with unused branch metadata.
- Existing path-projection test now checks root and nested worktrees with a diverged upstream; detailed counts stay one ahead and one behind.

Clean `git am` reproduced the result tree. The patch also passes `git apply --check` on top of the Core part of Dot #1292.

Git 2.56.1 subprocess benchmark, warm local synthetic repository with 4,000 unique commits on each side of the upstream split, nested worktree directory, 15 timed calls per variant in randomized order: median 30.771 ms (28.934–48.508) with branch headers and 2.995 ms (2.082–3.625) without. Excluding branch headers, retained Git records were byte-identical. This isolates the Git command, not full application latency or CPU.

Exact candidate: 787 Core library tests passed, 4 ignored; includes the native authenticated HTTP path endpoint and diverged-upstream fixture. Portable not built.
