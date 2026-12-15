# ARCH200 #0982: one scheduler loop for contiguous tool groups

Core `99d1f6b9dca80b58d55a2cfea3c3d47230c52b2a`; Dot
`59790d8938770ee9795ce37d836d544cb94de488`. Production +19/−26.
Patch SHA-256: `f089917dc44420ad5c235ce86cc3d4fd319b761f789e6b31e996d3160a5bbf01`.

Ordinary parallel calls and Task calls use one group collector and one
dispatch loop. Task still has its own role eligibility, delegated
permit and post-admission cancellation check. Ordinary ungrouped calls
take the same serial path; all calls still go through execute_tool_inner.
Result order, whole-group completion before a host error, and
continued execution after a tool refusal are unchanged. No changes to
tool authorization, slots, observer, hook or timeout behavior.

Strict apply/reverse checked on current, current + #0952/#0964/#0970/#0976,
historical stock `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, and the
complete 94-patch compatible archive. Patch first or last gives the same
respective trees. Extracted source fragments match across all four bases.

Narrow Rust 1.100.1 A/B: 2/2 tests per variant, 9,272 paired traces
(3,959,309 bytes, SHA-256
`a5d5fccfeed859b3b6fe41249f8318524f8a2ebe5f212463b34c8a862e5857c0`).
The fixture compiles the actual scheduler, activity check, profile
eligibility and task source check with real Tokio/futures and contract
types. It controls the registry, dispatch and permit responses. Cases
cover ordinary overlap/fences, serial/hidden/unknown calls, profiled
Task eligibility, delegated permit/denial/cancellation, result and
error order, and group sizes through 64 around the join boundary.
Two intentional fixture mutations (mixed group and inverted permit)
failed as expected. No external tools, real policy server, full runtime
or performance measurements.
