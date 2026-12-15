# ARCH199 #0976: one owner for session recorders

Core `99d1f6b9dca80b58d55a2cfea3c3d47230c52b2a`; Dot
`6cdc6eedf51cc976f278d8a9207d2157215260b3`. Production +51/−62.
Patch SHA-256: `f23b10d878e5743b7ba29b6db347a8111cea66e66d99d5c47113f0e0252ec8d3`.

Choose journal or no-op recorders at SessionState, with distinct turn and
detached attribution. Top-level tools pass the same recorder directly
to model and tool bindings rather than reading it back through a
private getter or constructing a temporary no-op binding. The workflow
context recorder wrapper, TurnSettled observer, tool recorder's owner
checks and execution authorization boundaries remain separate. No
change to public constructors, slots, journal entry types or permissions.

Strict apply/reverse verified on current Core, current with #0952, #0964,
and #0970 in both orders, and a 93-patch archive on historical stock
`ef797c48ce4b10e39b821d90f50b45593b26ff4d`. For that archive apply
#0542 first: it owns the existing workflow-context import. Applying
#0976 immediately after #0542 and then the remaining series gives the
same tree as applying #0976 last. Both sides' extracted source fragments
match across all three bases.

Narrow Rust 1.100.1 A/B: 2/2 tests each, all 216 paired observations
(3 ID sets × 3 storage modes × 3 sites × 8 ownership cases), with
73,278 identical bytes, SHA-256
`0c57676ff9c9fc101295fe067145ccca326ca3be8fee27d191105e895dc70395`.
Fixture compiles the exact production call sites, ToolExecutionBinding,
and both complete recorder implementations with real kernel/contract
types, replacing the storage and registry boundaries with controlled
test doubles. It checks that direct and nested tools share the same
recorder, detached ownership has no turn, cancellation reaches the same
scope, storage and registry refusals propagate, and hook or tool
entries retain their existing owner checks. Two deliberate fixture
mutations (wrong turn owner, replacing the shared tool recorder) fail the
test as expected. No whole Core assembly, real storage or tool execution,
or performance test.
