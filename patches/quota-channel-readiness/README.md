# Quota: let the response channel own readiness

Base: Proteus-desktop-extensions `c490d8b4970525629c0626465de7f58468cc51fd`.
Clean `git am /path/to/extensions.patch` reproduces tree
`3d53a77a96294dec207b510110f6e38785c0b99e`.

Previously the view tick used the worker's JoinHandle to check for thread
exit and then read a separate channel. The receiver can stage a value or
a disconnect directly; a single view may observe that result, but only
the session-wide tick publishes it to the badge and popup. Bounded fetch
slots, stale-model discard, access and HTTP/wire formats are unchanged.

19 Quota tests passed, including 8 native process tests. The native
completion test under continuous chat state updates passed 20 repeat
runs. New local tests check a submitted value while the sender remains
alive, one consumption, and distinct disconnect/provider errors.
This removes a dependency on thread teardown; no end-to-end speed or
memory claim and no Portable build.
