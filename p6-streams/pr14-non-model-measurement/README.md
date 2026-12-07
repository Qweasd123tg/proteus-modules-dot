# P6 / PR14: configured non-model frames on the same local stream owner

Test-only patch on exact Core `00c31156e3030a82a39b7fc9b2d76072db0898fb` → `a98fcea124d648b9cbde92977b76784a1d2bc54c`. Patch SHA-256 `3f97543bdd9ebc64f7831ba3c5f3716afce213c519b5bbdd2b1419e494694429`. Exact reversible apply checked.

The local real v3 broker launches the existing benign synthetic subprocess. It sends three typed millivolt readings through the same capped FIFO/cursor owner used for model streams. In this test the queue has four item slots and only one frame's byte budget; verify the sender actually waits on bytes. Test requires ordered frames, no broker drops in this small run, a separate successful worker terminal converted to Done, retired cursor and zero outstanding broker calls.

Native Core libtest of 634 verified source files, Rust 1.95. The configured non-model witness and existing model owner-drop control are listed in [native results](native-results.log). Compile the Core libtest on the pinned exact tree, keeping the relative Python fixtures in the workspace; run the two test names with `--ignored --exact --nocapture`.

No new consumer, API, permissions or real sensor. The first broker notification channel is lossy in general; the test proves local buffer backpressure, not end-to-end flow control to the worker. The synthetic worker finishes before the reader drains; it does not prove cancellation of a still-running measurement producer or standalone artifact retention.

New measurement witness: **1/1 passed**. The separate model owner-drop control
did **not** pass in this build. A follow-up catalog request returned
`catalog lost its component: Protocol`. Earlier exact runs saw the provider
restart and then the catalog succeed; this rerun shows immediate follow-up
is not consistently successful. Preserve the failed log and investigate
admission during the reset; do not claim the two-test run was green or
weaken the existing process/ownership guards.
