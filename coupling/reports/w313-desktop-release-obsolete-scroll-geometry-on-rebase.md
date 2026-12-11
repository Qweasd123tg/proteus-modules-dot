# Desktop: release un-reusable row geometry at revision replacement

Pin 9b15dcc52eb2b99ae7720e26ad57788f4e3c9469; Dot 62064bb4. One private lifetime adjustment in the viewport, independent from the disk-binding and saved-child patches.

On a changed baseline History::apply queues a height rebase, Chat::sync_height_rebase forwards it, and HistoryScrollbar::rebase_history enters Geometry::rebase. That code invalidates the resident range and clears the height/validity arrays. Vec::clear kept their backing allocations on the chat; an invisible view need not be laid out again. But when the next nonempty viewport is actually measured, refresh_observed always replaces both arrays because its previous range is None and the old validity length is zero. The two buffers were retained without reuse and overlapped construction of the next height buffer. Release them in rebase instead. This is not a general clear-cache-on-hide, and an unchanged revision keeps its normal fast path. Persisted/protected prefix facts, scrollbar anchor reset, exact native measurement eligibility and the cumulative prefix vector that *does* get reused are untouched.

Headless Rust: exact rebase, range-change branch of refresh_observed, rebuild_prefix and measured_height compiled with small cache/device substitutes. 2/2 tests per version, including 300 start/count/overlap combinations, zero rows, no prefix and clipped prefix. All restored estimates, cumulative pixels, stale flags and unmeasured-row results matched the oracle. Three single-thread allocator witnesses, using resident rows (not total stored history):
- One typical 50-row resident tail: 450→0 bytes while invalidated.
- 32 open views × 200 resident rows: 57,600→0 bytes while invalidated. At remount 64 allocations with either version.
- Six deliberately large resident views × 8,192 rows: 442,368→0 bytes retained; combined peak for these buffers across immediate sequential remounts 507,904→442,368 B. 12 allocations in either version.

Ordinary 50k history paged to a 50-row tail does *not* have 50k resident rows. Limited absolute effect in a single normal chat: do not translate this into a whole-app PSS, leak, FPS or latency claim. No full native GUI or allocator-return-to-OS measurement. Clean git apply --check. Regression test added to the product geometry module.
