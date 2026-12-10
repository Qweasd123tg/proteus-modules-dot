# Skip the duplicate substring search on top-level file and directory names

Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; Dot dedup `dee7743f3ec5b362247a743ca746d9a4fa054ec3`. Prior workspace patches addressed walking, scratch path allocation or query decoding, not this scoring branch.

For both a root file and a root directory candidate, the basename already *is* the whole folded path. Once the basename substring check fails, repeating it against that identical string cannot succeed. Proceed directly to the original subsequence scorer; all nested candidates still use the original basename-then-whole-path checks, including slash-spanning terms. Scoring weights, precedence, Unicode offsets, filesystem membership, result cap, wire shape, Git commands and file access stay unchanged. One guard in production; one additional assertion in an existing ranking test.

Rust 1.95 optimized standalone compilation of the entire exact search module on each side, real directory walk, exact Git listing and launcher with existing compiled contracts. Two clean runs. Each: four stock and four patched project tests passed (including a native Git worktree, ties/deleted tracked path/cap); one additional differential test passed, 9/9 combined. 54,000 score comparisons across root/nested paths, plain and slash-bearing terms, multiple terms and Unicode expansions. 28 complete serialized query results (including ordered entries and truncation) identical on temporary Git and non-Git workspaces. No live HTTP, full Cargo application, external network, FPS, or RSS test.

Ranking benchmark: the exact ranker, 20,000 supplied candidate paths, a query with no matches (no selected entries or file metadata checks), nine interleaved old/new batch samples per run. Times are microseconds for a full ranking pass, **not** end-to-end file listing or user-visible latency:

result-a.log
```text
rank-20k no-match root_percent=100 us: 2483 -> 1622
rank-20k no-match root_percent=10 us: 2725 -> 2653
rank-20k no-match root_percent=0 us: 2671 -> 2607
```

result-b.log
```text
rank-20k no-match root_percent=100 us: 2415 -> 1637
rank-20k no-match root_percent=10 us: 2881 -> 2687
rank-20k no-match root_percent=0 us: 2750 -> 2671
```

Flat absent-name scoring is the targeted win; do not extrapolate to predominantly nested trees or matches already found in the basename. An earlier prototype using a single reverse search over the whole path passed parity but slowed common successful matches (e.g. flat `subtree`, 42 → 70 ns/score); it and the broader prefix/forward-search prototypes were rejected, not counted or shipped.

Reproduce: `python3 verify-score.py CORE_GIT_SOURCE PATCH FROZEN_CARGO_ARTIFACTS_JSONL RUSTC_PATH`. Temporary worktrees and native binaries are local only.
