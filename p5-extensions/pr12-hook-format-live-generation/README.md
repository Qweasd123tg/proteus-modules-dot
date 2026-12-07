# P5 / PR12: select Hook/v8 context format at admission

Previously a compact request was chosen from an earlier worker manifest.
If the worker changed before dispatch, a strict older generation could
receive a compact payload it did not understand. The old runner reproduces
that with two real local Hook/v8 workers and no nested effects.

The broker now checks the feature for this exact export in the live generation,
before assigning an invocation ID or writing a frame. Only that typed
predispatch refusal permits encoding the original full input. The full
invocation retains the same parent, dispatcher and absolute deadline.
An accepted call is not retried because of a worker error. Public Hook/v8,
tool grants, and stored trace format are unchanged.

Apply 0001, 0002, 0003 and 0004 in that order. The 0004 patch corrects only
the test worker envelope assertion. For a permanent suite run the tests
listed in core.log and protocol.log (Core and module-protocol libtests).
The historical deterministic compatibility fault injector is included as an
optional diagnostic only; it pins the current cancellation-probe ordering
and is not needed in the permanent suite.

Six permanent targeted native tests passed (four Core, two protocol) and
the separate historical probe failed before, passed with the production
fix. Coverage includes one full invocation after replacement, no repeat
after accepted module error, nesting, exact original output, and the existing
3 MiB / 8 MiB and 9 MiB / 32 MiB cases. Core permanent tests were built with
a separate Task source fence also present; protocol libtest was compiled
directly against the ordinary pinned externs. No UI or Portable run.
