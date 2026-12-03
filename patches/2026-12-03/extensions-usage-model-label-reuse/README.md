# Reuse model labels while summing Usage totals

Extensions base: `1981a9bc21820da9ad76f32aa2215fcf3c1625fb`.
Result tree: `2894814546dd41b2f22e5fd5df459ed7a404ec91`.

Apply with `git am /path/to/extensions.patch` in Extensions. Clean application matched the source tree. Usage's 20 tests also passed with #1297 and #1303 applied on top.

The per-model summary used to allocate a fresh display key for every request. It now reuses one scratch label and only stores an owned key for a new group. Formatting has one shared owner. Keys containing slashes still merge by their existing displayed string; ties still use first occurrence and pricing math and order remain intact. No API, event, storage or widget changes.

398 exact workspace tests passed. The old and new native binaries emitted 15 identical raw views over a mixed synthetic dataset with alias collisions. An isolated before/after of the real summary on 19,500 requests and five display groups measured 32,167 → 13 allocation calls, 401,772 → 2,783 bytes of allocation traffic, and effectively unchanged peak heap (~2.1 KiB). Timing did not show a reliable acceleration; no process-memory claim.
