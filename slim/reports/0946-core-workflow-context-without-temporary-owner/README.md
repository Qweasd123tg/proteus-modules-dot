# ARCH194 / #0946 — stop constructing a temporary Workflow preparation owner

Current stock Core `8228ee1cfdbc733af0ed0afd9180aa4400d1eaf1`, historical
Core `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, compatible Core series
selected from Dot `cc36bacf43c6696d8f83e63dd7bf72949b1bf661` (including
`#0940`). The original repositories, index, source and refs were not written.

## Removed layer and unchanged boundaries

`WorkflowHostRuntime::prepare_context` no longer manufactures a uniform
`Arc<dyn ContextPreparation>` just for this call. The chat branch directly
borrows its existing selectable preparation service; the detached branch
calls its concrete runtime preparation as a local value. The detached
service no longer allocates a separate Arc box, chat does not take another
strong reference, and detached construction no longer happens before
`run_active`'s cancellation check. The detached service still captures the
same existing execution, attribution, cwd and absent Conversation.
The services themselves, primitive boundaries, module slots and registry
ownership are unchanged. One product file, **+16/−12**; deletion of a runtime
ownership layer, not a claim of smaller source or overall memory.

No changes to request scope, locks, successful or refused publish order,
turn/detached attribution, model capability or hook validation, error
precedence, or the model stream refusal. For a conversational invocation,
the start event is still emitted before the call and the completion or
failure event follows it; detached invocation still emits none of those chat
events. The report result and sink error are still propagated as before. A
borrowed chat service cannot disappear while its `WorkflowHostRuntime` is
borrowed. The standard trait boundary and its async-trait boxed future
remain. No edits to the new staged-text/history patch or to any read
contract.

## Reproduction and inspection

`python3 -B verify.py` pins the compatible patch series byte-for-byte to
this Dot SHA. Uses a private transient git index and object directory only.
Applies the candidate in both orders for all 21 trees (stock, full
89-layer archive, current with/without pending 25 archived changes and
selected intermediate/special order variants); checks exact reverse tree
each time. The `#0934` after-`#0928` historical variant is used once; no
`#0631`. Unchanged callback arm/RPC and lifecycle source receipt hashes are
in `equal-untouched-program.tsv`; exact fixture selection hashes are in
`fixture-receipts.tsv`.

Current `a7a5666e3b76a7c193f1140d9cf40b16f4c5227c` →
`a81d184cb3a351011e8aa19998bb6e92ebf68de0`;
historical stock `7e4105b1da86c30c3c30a412655f1aa1198f7faf` →
`f0b9b1d52a993d5ab81a6d1869e0603e0e76a07d`;
full archive `f1c0ee823ef04b14a8f3375ec9e8e4d4f41aea60` →
`da0d7382a4ee575bd9984153fd9e31995cb8d032`;
current + pending `e28d828e84d50bccdfba7f081ab5b82ad92f55e3` →
`518aab4cf9c0c80a649c51f56395f01311be4542`.

Run `ARCH194_REPEAT=2 bash run.sh historical-stock-before historical-stock-after archive-before archive-after current-before current-after current-pending-before current-pending-after negative-stream negative-report`.
The Rust 1.100.1 targeted fixture compiles actual source bodies of
`prepare_context`, `attribution`, `run_active`, actual complete
`RuntimeContextPreparation` and its six shipped tests. Narrow in-process
wire verification compiles the actual workflow callback routing arm,
decode macro and shared JSON encode/decode implementation; it does not
fake broker scope/invocation capabilities. The execution and workflow
contexts, Tokio operation gate/cancellation, EventEmitter and DTO types
are native. The relevant SDK/RPC definitions are byte-identical at the
stock current and original historical pins; the compiler inputs use
the fingerprint-verified warm Rust dependency artifacts. The transport shell, hook implementation, event sink,
Conversation reader and model-stream active flag are controlled fixtures.
No provider requests, child processes, real broker, full Cargo build, GUI,
or end-to-end release benchmark. No measured application RAM/speed claim.

## Verified result (authoritative run)

**10/10 tests in all 16 runs**: eight exact native fixtures (four trees
before/after), each executed twice. **160 observations per run**, one
byte-identical 193,785-byte trace, SHA-256
`aa39c45fd8e445aad52d5a3089ebae9f2d3a8e5f00666b4282b3a033ce69e0dc`.
That is 1,280 paired comparisons including repeat/stack coverage, not
1,280 independent scenario definitions. The 160 scenarios cover ordinary
chat with its own preparation service and Conversation, an alternate chat
service, detached operations, start/end sink refusal, hook refusal,
pre-cancellation and cancellation with a pending hook, busy/model
stream gates, and exact in-process workflow callback JSON/error behavior.

Both negative controls failed as expected: skipping the active-stream
check let that gated scenario run; dropping the completion path removed
the expected report in the chat trace. `native.log` is the authoritative
run. `native-try.log` is earlier **9/9 ×2** current-only coverage,
124 observations per side, before the exact RPC callback test was added;
not combined with the final totals. No compiler outputs were retained
in the workspace or temp directory.
