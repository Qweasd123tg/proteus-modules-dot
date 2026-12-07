# PR14: separate provider retirement from catalog recovery

Native exact local Core tree `14fd0d071f4251e5ebbba0ca0b29bfefb5124688`. Patch is test-only; no broker/client/protocol changes. Base `a98fcea124d648b9cbde92977b76784a1d2bc54c`, 634 pinned source files, forward/reverse test patch checks. SHA-256 `e6a2e26acb81a17c531fd8b5f93ed7d5a6d8dbd642235e97b066de89a02b5a0a`.

Previously the real worker's cancellation marker appeared before its invocation settled. An immediate request could reach the old generation just before that generation was retired for a late callback; [prior failure](already-observed-unfenced-race.log) preserved. This diagnostic instead waits for an independent worker marker then waits for no active/pending invocations or callbacks, before making **one** fresh catalog request. No retry.

[Results](native-results.log): 5/5 independent owner-drop runs. Every run retired generation 1 for a recorded late callback, had zero in-flight work before the catalog request, and the new request succeeded on generation 2 with no further reset. The separate non-model typed FIFO/terminal witness passed 1/1 on the same binary.

This does not guarantee an immediate concurrent read during old-generation reset. A generic `ComponentLost(Protocol)` can also mean an invalid response from the requested operation; it is not sufficient reason to silently retry, and no modifying operation is replayed. PR14/P6 remains open.

Run both fully qualified function names from the native log with `--ignored --exact --nocapture --test-threads=1` on a Core libtest binary from the exact tree; keep the checked-in Python fixtures in their relative paths.
