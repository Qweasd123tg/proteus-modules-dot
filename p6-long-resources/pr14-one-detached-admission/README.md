# P6: source-only regression for one detached admission

`0001-core-test-one-admission.patch` adds one Core unit test. It captures the ID
before dispatch using the existing private `AgentRuntime::admit_execution`
method and binds it with `bind_detached_tools(&admission)`, not the convenience
`execute_tool` wrapper which creates another admission. The original ID appears
in the bound scope, in the invoked tool's detached `ToolContext` attribution,
and on the actual Core AfterTool hook input paired with the expected
`ToolResult` (a no-op hook returns it unmodified). The test reads no ID from
tool-supplied text or metadata. The payload is not an authority.

The test uses an in-process tool, a model-free runtime and an empty catalog;
no external reference worker or storage fixture is selected. This is not a
claim that no in-memory session type/ID is constructed by the runtime, nor a
durable completion, external worker, application-owner or recovery test.
No production code, helper, wire API, default behavior or permission changes.
An installed caller would still need its own trusted owner capability, admit
once, validate a successful final result, and preserve that same identity in
the durable records and across a fresh Core process. AfterTool is an
observation, not terminal success or a write authorization.

Checks: rustfmt, full exact-tree cached apply/undo in an isolated object
database, and direct `rustc --test --emit=metadata` type-check of the
candidate, exit 0 in 28.398 s. The materialized 1,079-file tree was verified
before and after; 27 extern artifacts rechecked unchanged. This was not
Cargo, a linked native compile, or test execution. See `metadata-verification.json`.
The reproducible source expansion was removed afterward;
the patch and proof database were retained. To run the test:
`cargo test -p proteus-core --lib detached_tool_result_keeps_the_existing_execution_admission`
from a matching Core checkout with the patch applied.

Patch SHA-256:
`2a54ea91dfbfd7586ce2690e7dc72d9583c45e5eec1cb77873ed156b01897e2d`.
Exact base/result/roundtrip trees: see `exact-tree.txt`.
