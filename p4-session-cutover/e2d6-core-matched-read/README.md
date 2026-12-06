# P4 / E2d6: Core calls the exact native storage reader

Core's private one-shot matched storage helper now selects the fixed
anchored-read family and validates the reply. It reuses the existing
independently selected component descriptor and process checks. The
ordinary storage path is not called or changed; no general user-provided
method, new permission or writer is introduced.

A native Core test binary loaded each actual original synthetic profile,
validated its effective selection and exact descriptor, and called the
new production helper against the pinned non-test Modules worker from
the preceding native-worker packet. Both existing disposable migrated
receivers (JSONL and SQLite) returned the complete expected typed state
and terminal receipt with the original UUID. Neither test passed a
prepared result or expected terminal to Core. The independent controller
compared the entire reply and checked durable bytes and file identities.
Only the pre-existing stock lock PID was updated in each case.

Apply 0001 on Core private-wire tree
`983527fd39e047b9a540457f2b38ad495c39707e`; result
`e1645cbd6335bbb03ff63d7b0e414ae091339647`.
The optional native witness 0002 gives
`3137dad25a6d0782287c7886d9617e568f8291d2`.
Its worker is pinned at build time; the source and state check uses the
same synthetic cases as the preceding native-worker packet.

The production helper ran inside a Core test executable, not an
installed Core application. No HTTP route, normal launch, Desktop,
live write/continuation or complete P4 transition is demonstrated.
