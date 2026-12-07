# P4 / E2d9: Check the selected UUID before restoring an existing chat

The existing resume and streamed-resume requests gain an optional
expected session UUID. With no UUID, the existing path-only contract
and response shape are unchanged. With a UUID, Core accepts only
the exact catalog directory and its actual occupant. A live resume
checks the admitted handle. A cold resume uses the same descriptor
it would pass to the storage reader and writer, but checks that
descriptor before history/cache preparation or a streamed preview.
A stale pair does not open a different chat. The private immutable
attach checks the same expectation under its settled-session gate.

Apply 0001 on the E2d7 Core production tree
`3e5887ffa4a8fe30df3824a7146521781df46df1` for
`a3550534d38aa427eb4852dd6eb00ab21e600968`. The prior E2d7
witness plus optional 0002 yields
`83d0d9903dabd0875122bd812e93b322eaf2c532`.

A UUID is a selection check, not a grant; existing permission,
ownership, and attach boundaries remain unchanged. Older Core
versions have a strict request decoder and do not accept this
new optional field; a caller must not downgrade a stamped
selection to path-only after rejection. This package does not
switch Desktop, startup's existing preferred-path behavior,
the product migration dispatcher, or writable continuation.

The exact Core test binary ran the existing ordinary HTTP handlers
against synthetic sessions and a real local stock storage process.
It refused an incorrect live UUID and a cold mismatch before any
history frame or live admission; the right pair opened that exact
cold journal. History file bytes and the existing live chat were
preserved. Two legacy path-only checks also passed. The prior
private immutable API was rechecked on both backends (20 existing
reads plus three focused tests). This is not native Desktop or an
installed cross-version pairing test.
