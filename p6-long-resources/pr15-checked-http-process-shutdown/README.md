# P6 / PR15: HTTP shutdown reports unconfirmed owner shutdown

The authenticated process-level HTTP shutdown endpoint now uses the checked
close result for each registered owner in its existing server snapshot.
An owner that has not settled causes the ordinary error reply (HTTP 200,
`ok: false`), not a server-stop signal. The live owner and history are retained.
All owners are still attempted; a later explicit shutdown can succeed.
No endpoint, permission, or process-wide admission semantics were added.

Apply the single patch after PR15 generation-scoped owner drain and its
bounded close. A native in-process HTTP router test held a real pre-attach
reservation with a zero-duration test deadline, checked the error, absence
of shutdown signal and retained live session, then released the reservation
and observed successful shutdown. This test did not open an HTTP socket or
spawn a separate CLI. The four owner/HTTP deletion controls include a
separate real local peer. Five native filters passed on the exact Core
tree in inputs.json. No Desktop, Portable, whole-process-group kill or
global accept-loop race guarantees.
