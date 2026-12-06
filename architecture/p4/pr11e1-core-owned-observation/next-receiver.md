# Next: confirmed receiver, not a second owner story

The exact read decision is separate from write authorization. A normal
Core launch must not use a reported CommittedGenesis as a writer grant
or send a stock Open as a fallback. A useful next reader reuses the
existing prepared owner verification and returns the checked resume base
instead of verifying and immediately dropping it. Audit can remain in
Modules and be verified as a stream.

Core should receive one constrained selected read view with real session
identity, canonical workspace, unchanged exact public slot address and
independently checked seed/binding. Do not reconstruct private Modules
key JSON in Core, reopen a request-supplied directory, or duplicate the
old authority ledger. ObserveExisting does not yet implement read-only
launch in the actual worker; it cannot be enabled by secretly using a
writer. A private IPC frame is smaller than the maximum archived base;
do not transmit arbitrary entire base/audit/aux in the observation reply.

Attach the imported read view under an actual prepared runtime binding
without clearing the legitimate loaded profile's storage field. A None
value currently means instantiate from profile in the runtime registry.
Use an explicit internal source choice for a verified read-only runtime.
An explicit ordinary choice must still verify the expected session ID
when it subsequently acquires the writer: classification and open can
race. Any progressed receiver needs its proper verified current owner/head,
not the initial zero assumption.
