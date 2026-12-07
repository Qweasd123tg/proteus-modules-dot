# P6 / PR-14: one owner of model stream cancellation

Before the first poll, the invocation handle owns the result receiver.
Once polled, its result future owns that receiver. Dropping either closes
it and wakes the broker, which already cancels the invocation. The removed
stream-only guard also issued a cancellation and synchronously waited for
a broker control acknowledgment. Metadata calls keep their existing guard.

Apply this patch to Core source with the existing TerminalReceiver Drop
owner. The native trial used the exact composed tree and fixtures in
inputs.json, with one physical worker and same-PID sibling checks for the
polled and unpolled wait cases. The other two checks cover backpressure/
release and protocol or provider failures. All four targeted tests passed.
Run the four test names in native.log independently with
`cargo test -p proteus-core --test model_process TEST_NAME -- --exact`.

No network model requests or full application run. The change removes one
synchronous wait, not every possible wait on Drop. A local close is not
proof that the external provider stopped. No measured latency claim.
