# Core: materialize only the Git commit parents the view uses

Core baseline `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; deduplicated against Dot `architecture/reduce-coupling@d04e271c5a3ba06a00efd047d62bf4042601156c`.

**Change.** A commit detail card displays *all* parents, in order, but the per-file historical diff is defined against the *first* parent. The private resolver used to return an owned vector of all parent IDs to both callers; then each copied the first ID again to build its diff. It now applies the requested projection while the captured stdout is live. The card still collects all IDs; the file diff takes just the first. The base borrows that owned ID, or owns the same Git-derived empty tree for a root commit. No public API, change to Git invocations, new Git writes, cache, path handling, filesystem validation or permission change. Git still emits the complete parent line, and its output limit and lossy UTF-8 behavior are unchanged. Only Rust-side materialization is reduced.

**Native target.** Rust 1.95.0, build stock with `cargo test --frozen -j1 -p proteus-core --lib --no-run`, run the entire `app_server::http::tests::workspace_git_history::` suite serially, apply the patch to that tree, rebuild and rerun. **8/8 before, 9/9 after**. The new temporary-repository merge fixture has a unique file on each branch: the card lists both parent IDs in order, the side-only file appears added against the first parent, while the first-parent's unchanged file is absent from the diff. Existing tests cover the root's empty-tree base, ordinary commit, detail files, per-file diff, nested and linked worktrees and related views. This is native Core + local Git; no Desktop or network.

**Isolated A/B.** `python3 verify-parents.py <local-Core-git-clone> ready.patch <rustc>`. Extracts the actual two projections, resolver parent conversion and base selector, replaces Git/stdout and the empty-tree command with inert fixtures, and counts allocation/reallocation requests just for producing the parent projection and diff base. 40- and 64-character synthetic IDs, 0/1/2/8/64/256 parents, ASCII space/tab/Unicode whitespace: all 72 combinations of card/diff produced exactly the same ordered parent list and comparison base, twice. Selected results on x86_64 Linux for 40-character IDs (calls / cumulative requested bytes):

| Projection | Parents | Stock | Candidate |
|---|---:|---:|---:|
| File diff | 1 | 3 / 176 | 1 / 40 |
| File diff | 2 | 4 / 216 | 1 / 40 |
| File diff | 8 | 11 / 648 | 1 / 40 |
| File diff | 256 (synthetic) | 264 / 22,472 | 1 / 40 |
| Whole card | 2 | 4 / 216 | 3 / 176 |

The unchanged zero-parent result uses the same synthetic empty-tree return. The file diff still must run Git; these counters are not Git process counts, total application memory, or a latency measurement.

Patch SHA-256: `ef8312d4910ba8c4379a0bbf45db628e53f47645ec19b5f535859486ca563972`.
Witness SHA-256: `ee125e169fbc042887670c2265bf8b3f2a741e4493554ab245eaae177d210525`.
