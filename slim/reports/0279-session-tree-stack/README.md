# 0279: Build the session tree without an all-session row table

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. [Patch](../../ready/0279-desktop-build-session-tree-with-parent-stack.patch). Production +28/−37 (−9). Build final rows directly with an iterative stack of unfinished rows instead of materializing a table for all sessions and then walking it backward. Keep ancestry, hidden rows, group and sibling order, marks, recency and iteration rather than recursion. Existing parent/index storage is unchanged.

One exact hunk. Focused Rust 1.100.1: 15 existing extracted tests per side and one differential harness. 16,128 small lists and eleven large cases (to 50,000 sessions), same projected structures, active paths, query matching, marks, archive and cycle handling. Deep equality was walked iteratively; normal teardown of a deep finished tree was not tested and its type did not change. No GPUI, whole-app build, or memory claim.

## Follow-up: allocator count with statically linked Rust

The same source/fixture was rerun with static Rust 1.100.1 std and a counting GlobalAlloc. All 32 checks and 16,139 list comparisons repeated. Peak live bytes requested during `arrange` fell in all 11 large fixture shapes. For **50,000 sessions** (not messages): flat 7,044,612 → 4,644,612; wide 9,969,148 → 5,775,020; chain and cycle 18,174,628 → 10,520,492; mixed 17,381,540 → 6,845,628. Flat retained bytes after return stayed 3,670,208. These are live allocator bytes within the isolated function, not PSS, GUI memory, or a latency benchmark; teardown of deeply nested results was still not run normally. No new code patch.
