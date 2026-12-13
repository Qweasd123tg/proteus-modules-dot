# 0239 — Remove the always-empty session catalog from Desktop startup

Desktop `784ffa11ba26cd473255d6d8e60df826ae03de1f`; SHA-256 `812470e28be029e4fe9998da24768aa219c228fbf223f560a73c3a3fd5c558cb`. Remove a private Bootstrap field no caller populated. Success explicitly clears the old catalog and arrival marker as before; failure keeps the previous state. Session discovery, the active project, and all expected startup requests are unchanged. Four tests now verify the project keys rather than an unpopulated field. Product +3/−4, no deleted tests.

On both sides: 106 tests (86 tabs, 19 startup functions with in-memory adapters, one additional 1,536-case matrix). All 1,536 traces matched including 960 successful and 576 failed starts. Actual finish_startup and startup selection bodies with observing window/backend callbacks, no actual HTTP/GPUI or Codex process, no startup timing measurement.
