# Workspace file search: construct a relative path only once

Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`, Dot dedup `5f9c1d41342004909a92a31045da9f2aaa7dea84`. Scope: `app_server/http/workspace/search.rs::walk`, the fallback for workspace/file picker searches outside Git. Existing #0516 optimizes the **ranking** pass; this changes directory enumeration before ranking, not the Git index or the rank function.

Rust's directory iterator already yielded an owned UTF-8 basename. At the root the path is that name; move it rather than joining it to an empty path, which copies its bytes. Below the root, reserve space for the directory, separator and basename once before pushing both components with the native OS path APIs. A skipped Git directory or failed file-type lookup needs no relative path. Same directory-entry cap, increment and stop position, traversal order, error handling, UTF-8 filtering, symlink behavior, ranking and HTTP fields. No files are edited by search.

## Native verification

Stock and exact candidate compiled independently with `cargo +1.95.0 test --frozen -j1 -p proteus-core --lib --no-run`. Ran all native workspace search unit tests and the four HTTP-module Git workspace search regression cases. The new test enters the top-level search function from a real non-Git temp directory with root/nested Unicode matches, a link to a directory, non-UTF8 file and an ignored nested `.git/` tree; it checks the returned paths and truncation flag. No real provider network, graphical picker, whole-app benchmarks or unrelated workspace suites.

## Isolated native allocation differential

`W139_CHECK_CAP=1 python3 verify-walk.py CORE_GIT ready.patch RUSTC` extracts both full pinned Rust `walk` bodies, compiles them with native Rust, and compares complete results in the same real temporary filesystem. Fixtures also check independently expected rows/size and flags. Alloc/realloc calls and cumulative requested bytes include filesystem iterator and output storage; “capacity” is the sum of the returned path strings' capacities before callers rank or release them. They do not represent process RSS, disk I/O, elapsed time or allocation peaks.

| Fixture | Output, truncation | Calls before → after | Cumulative bytes before → after | Returned string capacities before → after |
|---|---|---:|---:|---:|
| Empty directory | 0, false | 5 → 5 | 197 → 197 | 0 → 0 |
| Missing directory | 0, false | 3 → 3 | 123 → 123 | 0 → 0 |
| 1,024 files at root | 1,024, false | 3,086 → 2,062 | 114,785 → 93,281 | 21,504 → 21,504 |
| 1,024 files below three directories | 1,024, false | 5,158 → 3,106 | 222,961 → 134,848 | 73,728 → 40,960 |
| Mixed names/links, `.git` file vs directory | 6, false | 58 → 46 | 1,462 → 1,342 | 94 → 61 |
| 50,001 root entries (budget) | 50,000, true | 150,021 → 100,021 | 4,073,623 → 3,673,623 | 400,000 → ~239,000 |

Returned file order matched in every same-directory A/B, including the capped case; the exact capacity on that case depends on which numeric basename falls outside the filesystem's first 50,000. Temporary fixture files were removed after measurement. No claim of speedup in normal Git-backed workspace search.

Patch SHA-256: `b2b53f2778476547e0df3bab5717153099f6e70990d4a64ca6c0ad325fb92ed7`. Optional differential harness: `f6151a8ba2120372e895b642a2bbee6ebe087f08b3e39146cbc5b0470cbe55c0`.

Verified native results: **8/8 before, 9/9 after**. All six isolated filesystem scenarios matched, including the entry-budget boundary. Independent clean application was also checked on top of Dot #0516.
