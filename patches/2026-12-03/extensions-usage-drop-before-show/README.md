# Release the Usage snapshot before writing its view

Base: `1981a9bc21820da9ad76f32aa2215fcf3c1625fb` (Extensions).
Result tree: `c7af2d6d7f4bbbd97d1a5fde07bbbf611fc19b84`.

Apply in the Extensions repo with `git am /path/to/extensions.patch`. A clean apply reproduced the recorded tree; patch preflight also passed on top of #1296.

Usage owns the borrowed response until its page is built. The output already owns the projected widgets, so the report is dropped before the synchronous write to the host, as in Analysis. Oversized reports are not cached and no longer stay alive behind a slow reader; cached reports keep the SDK-owned reference. No cache rules, HTTP calls, widget fields or behavior change.

Exact Extensions workspace suite: 398 tests passed. Two actual extension binaries sent the same raw NDJSON (three fresh processes per variant per case). With stdout's 4 KiB Linux pipe confirmed blocked, the 19,500-request synthetic report (9,273,480 bytes, no padding, over the 8 MiB cache limit) measured 76,845 → 75,521 KiB PSS for the Usage process. With a synthetic 9 MiB padding string to isolate lifetime, the same blocked instant measured 12,569 → 3,293 KiB; the small cached control stayed effectively unchanged (3,185 → 3,193 KiB). These are medians under deliberate backpressure, not a peak or application-level memory benchmark.
