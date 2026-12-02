# Reuse the validated session directory for display snapshots

Upstream: `Proteus-harness/Proteus-modules`, base `00a2d208bf3864045dbdc8e117709e1e8f388707`.

**Remove:** The preliminary `checked_path` in `OpenDisplaySnapshot`. It resolved the locator and read the control and session identity, then `describe` immediately did the same checks and returned the directory. The display snapshot now takes that directory from the descriptor. Both JSONL and SQLite use this entry point.

**Keep:** `describe` owns locator and descriptor validation, including generation and physical session identity. Journal replay, the pinned digest, projection negotiation, catalog cache publication and writer boundaries are unchanged. No storage format or IPC schema changes. This removes one call to `checked_path` by construction; no wall-time claim.

**Verify:** 124 tests passed, 1 manual I/O test skipped (`python3 scripts/test.py -p session-storage -p proteus-session-storage-module`). Baseline and candidate workers returned identical projection and first display page for both backends, excluding only generated snapshot UUIDs, and left journal bytes unchanged. Apply check passed forward at the upstream base and reverse at the candidate.
