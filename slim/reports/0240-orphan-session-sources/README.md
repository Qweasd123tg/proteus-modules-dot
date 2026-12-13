# 0240 — Remove disconnected session source and put coverage at the current owner

Two parts, one change. Apply the accompanying **modules-tests.patch** to Modules `cf544e6063cd434ccb28e4e56748aee6d0e74078` first, then the ready Core patch to `4ea55a2ad91b7cdcf9e20d94cf11119c14cf5803`. Do not build these two revisions together as a release. Both changes are source-level and independent of transport versions.

Core removes 27 lines in an uncompiled duplicate checkpoint adapter and 131 lines in an uncompiled former identity test file. The active remote checkpoint owner and both live checkpoint tests remain. The six identity scenarios are covered by two runnable tests at the Modules owner (+56 test lines). Total −102 source lines and no change to active runtime code. All 522 Core Rust files were checked at exact Git blob IDs for the old entry points. Apply/reversal checked. The real Modules identity file and actual temporary paths had one passing test before and three after, three runs per side. No mixed-version or full release run.

- Core patch SHA-256: `56edbe6b3044ed9e426b510fb7189b9fc0a7b8249a06f4089f3a764692ee7bdb`
- Modules test patch SHA-256: `d4d38dc07acb2c9623a207b1d3e0d65be145f7a23c98f0acf9970183dbbf014c`
