# Git read-only safety preflight: remaining storage stage (research only)

**Owner:** Core/contracts agent. No Core or Modules product files changed. No recommendation to disable or bypass the filter check.

**Pinned source:** Proteus-core `6b35ec528b44cf42c3fcd17206ced1f26d0efea5`, `crates/proteus-contracts/src/git_support.rs` blob `ff00f31393fa1386d6ee30b1ae8258b4445ff05c` (SHA-256 e038052b50517a8d04ae73f40781e21bd5228dfddf563c20631e47f06dde6f9b). Main path: `protect_readonly_git` lines18–157; path discovery and attribute scan lines97–155; `metadata` lines175–228. Modules git-tools calls this before launching status/diff.

**Fixture:** Git 2.56.1, isolated real repository, 20,000 committed files `project-subtree-NN/example-source-file-NNNNNNNN.rs`, 13-byte ASCII body, no attributes. Global/system Git configuration disabled for the test; second variant adds local `filter.research-unused.clean=/bin/false`, matching no files. The real protected command receives the existing driver-disabling flags. Exact pinned preflight source compiled with Rust 1.100.1 -O (tests excluded), CPU5 affinity, 7 batches of 3 calls; wall medians, not CPU time, and system file cache not cleared.

| Variant | Safety preflight | Final protected status |
|---|---:|---:|
| No configured filter | 3.997 ms | 57.924 ms |
| Configured, unused filter | 102.987 ms | 47.885 ms |

Capture sizes: `ls-files -z --cached --others --exclude-standard --deduplicate -- .` = 1,020,000 bytes; `check-attr -z --stdin filter` = 1,400,000 bytes (20,000 path/attribute/value records). Existing caps: 8 MiB/16 MiB respectively. Full attribute output is collected before its first semantic parse; input path Vec is moved to the stdin writer and can overlap with output collection. Thus no claim that both full capacities always coexist, and no measured PSS or predicted speedup.

**Minimum work:** inspect effective Git configuration; when a nonempty executable driver remains, disable its execution on final command, resolve worktree root, enumerate all relevant paths using existing Git semantics, evaluate attributes for each path and reject the first disallowed/malformed record. Read-only must remain fail-closed. A cached prior status/path list or mtime cannot serve as current security evidence.

**Conservative candidate for Core owner:** leave successful `ls-files` barrier and path Vec unchanged. For `check-attr` alone, replace full stdout Vec+second scan with bounded NUL field parser, retaining current record and first semantic outcome while continuing to drain stdout to the current limit+1. This removes the full attribute capture in normal bounded-record workloads; do not claim lower bound for arbitrary huge record without further work. An optional later pipeline between subprocesses requires independent race/error-equivalence analysis; no need to change process ordering now.

**Must preserve:** current environment removals, config precedence and driver disabling flags, root handling, cached/untracked path coverage, NUL framing (including existing empty path termination and trailing field behavior), exact first semantic diagnostic and lossy path display, raw non-UTF8 handling, both byte ceilings and overflow probe, stdout read failure/kill/wait/stderr error precedence before semantic errors, independent stderr drain and stdin writer cleanup, exit-1 behavior, no final status/diff on rejection. Do not return early after first matching attribute: a later metadata failure or cap excess currently overrides it.

**Test plan:** existing Core Git safety tests unchanged; real Git clean/no-filter/unused/matched-filter, nested cwd and non-UTF8 names, precedence and configured filter marker proving never executed. For explicit malformed framing: all chunk boundaries, empty/unterminated fields, invalid bytes, first semantic error plus later metadata timeout/nonzero status/read failure/overflow, exact cap and cap+1; compare error text and final command admission. Fresh-process A/A+B with parent/child memory separately, actual subprocess bytes and whole-preflight wall/CPU distributions, cold/worktree cache controls. This is a research handoff only: no patch, no benchmark gain claim.
