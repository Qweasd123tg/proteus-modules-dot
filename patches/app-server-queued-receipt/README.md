# Core: one queued-message response

Base: `9086414315e74c24fa576024025bf16255ade7a1`.

Before: blocking HTTP and asynchronous HTTP used the local HTTP encoder (with
an extra wrapper for the request ID); stdio implemented the same five-field
encoder again. After: all three call the private app-server queued-message
response builder. Only asynchronous HTTP passes a request ID. The response
envelope and field names, including omission of the queued text, are preserved.

The runtime still owns admission, queue ordering, editing/deletion, and turn
state. HTTP and stdio still own dispatch and reply delivery. No new module,
dependency, transport, or change to permissions or queue semantics.

Apply on the recorded Core base with `git apply --check core.patch` then
`git apply core.patch`. Check the receipt for test scope. No performance claim.
