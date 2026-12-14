# 0279: Build the session tree without an all-session row table

Base Desktop `1a049e3a8f449ab8ec85f99806b25c1127e18e33`. [Patch](../../ready/0279-desktop-build-session-tree-with-parent-stack.patch). Production +28/−37 (−9). Build final rows directly with an iterative stack of unfinished rows instead of materializing a table for all sessions and then walking it backward. Keep ancestry, hidden rows, group and sibling order, marks, recency and iteration rather than recursion. Existing parent/index storage is unchanged.

One exact hunk. Focused Rust 1.100.1: 15 existing extracted tests per side and one differential harness. 16,128 small lists and eleven large cases (to 50,000 sessions), same projected structures, active paths, query matching, marks, archive and cycle handling. Deep equality was walked iteratively; normal teardown of a deep finished tree was not tested and its type did not change. No GPUI, whole-app build, or memory claim.
