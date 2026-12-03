# Quota: ignore unrelated incremental chat state when deciding to render

Base: Proteus-desktop-extensions `c490d8b4970525629c0626465de7f58468cc51fd`.
A clean `git am /path/to/extensions.patch` reproduced tree
`2e048a2d60568c6894104d0d180ccef12cddcd95`.

Keep the per-session state and epoch updates. An opt-in package can
provide its render key; Quota uses the existing full `config.model` value
used for request invalidation. An unchanged key skips the extra render
pass. Other packages keep the SDK default. Model changes, HTTP result
publication, snapshots, explicit renders, actions and timers are unchanged.
No IPC protocol change.

Native fixture: while the HTTP result is withheld, send 32 unrelated
context updates with badge and popup open. An explicit render of a distinct
view is the FIFO fence. The old process sent 64 redundant view frames.
After the patch it sent 0, then both views displayed the released 80%
result without a second HTTP call. This is frame count in the fixture,
not an app-wide latency or CPU measurement.

18 quota tests and 98 SDK tests (including one doctest) passed.
Applying #1314 on top also passed all 118 tests in those packages.
No Portable build.
