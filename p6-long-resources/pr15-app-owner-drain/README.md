# P6 / PR15: settle an AppServer's own children when closing

A child can outlive its submitting turn. The old AppServer closed its run
owner while that child was still running, then reported Shutdown. Reproduced
with a real stock local peer and a synthetic model that records the exact
start/cancel state.

An AppServer now closes its own incarnation, not every child with the same
session ID. New reservations are stopped; an already admitted late attach
still belongs to that owner and is settled through the existing monitor.
The existing root-run close and pending prompts are handled before waiting
for the detached monitor. The separate monitor wait is bounded at 10 seconds.
A timeout is an unconfirmed close: no successful Shutdown signal or permission
to delete this session. It is not a promise to kill a whole process tree,
nor a total deadline for every phase of AppServer shutdown.

On the existing deferred-display-close source stack, apply the four numbered
patches in order. The first patch alone is the negative witness. Green native
coverage: real peer cancellation before Shutdown, late attach and a second
owner of the same session unaffected, and timeout without false settlement
or delete permission. Five existing native regressions also passed (deletion,
root-run admission, approvals and unanswered input). Run the exact test names
in native.log using the existing local fixture binaries pinned in inputs.json.
No public protocol or permission expansion, external provider, Desktop/Portable
run, or separate end-to-end test of the new stdio failure response.
