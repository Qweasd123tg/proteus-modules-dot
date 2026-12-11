# W289: discard superseded history before materializing an acknowledged model projection

Proteus-harness/Proteus-modules f01caab3a939fe7ba415e4a6e95f6d6478331cdb, workflow/coding-workflow/src/scaffold/preparation.rs. The common checkpoint path now moves host-accepted messages into the durable slot immediately **after** validating the current user and retiring acknowledged result bindings. It then builds the independent model projection. If the outgoing model contained no request-only context it is dropped before copying the authoritative canonical messages. With request-only context the same anchoring and merge algorithm still applies. No message comparison heuristic, format or permission changes. Neither errors from the host nor a missing current-user anchor adopt the candidate; detached ACK handling, pending preparation rollback, and tool-result retirement are unchanged. This is about ordinary authoritative ACKs and not W287's compaction staging.

Three native coding-workflow test suites (stock, patched, stack #1421+#1428+W287+W288+W289): **141/141 each**, 139 existing tests plus two synthetic fixtures. Direct/reverse clean application and ordered strict stack application passed. Fixtures only used an inert in-process host; no credentials, external requests or actual tools. Native tests also exercise malformed/missing anchors, changed/reordered messages, deduplication-independent anchor ordering, request-only context and bound results.

Isolated test allocators tracked highest simultaneously live requested Rust bytes above phase entry, not cumulative allocations or RSS. 48 direct scenarios across 32/5000 older 256-byte texts, modes plain, request context, missing user, detached, three before/after replicates. The test host has the acknowledged value prepared before this phase. The before- and after-state histories are asserted by value, including updated text, added steering and an independent request-only row.

| 5,000 older texts, phase | Before (bytes) | After (bytes) |
|---|---:|---:|
| Accept ordinary checkpoint with no request-only rows | 2,750,645 | 1,112 |
| Accept with request-only row | 140,392 | 1,112 |
| Reject missing current-user anchor | 1,171 | 1,171 |
| Detached response | 1,112 | 1,112 |

Twelve separate **complete normal single-loop workflow** runs used the stock fake host generating authoritative ACKs on demand, 32/5000 earlier texts, three replicates per version, no tool execution. A synthetic model returned “done”; the real workflow retained it and checkpointed successfully. For 5,000 texts, the whole-call peak above entry fell **12,428,479 → 12,332,489 B** (−95,990 B, 0.77%), not 2.75 MB. At 32 texts it fell 93,039 → 91,935 B. The existing FakeHost records requests and checkpoints; figures neither predict process-tree PSS nor establish a latency change.

ready.patch: c7893c77afa85d7c02dd39c6246ee3649f4ba12ad106a94a134fff2a0d20b239. receipts.json: 123255dea43d0665dd7e61ae6f8dc7fe2f5e2ce9b99bbed840dd4e444570d10e. full.json: 5b1463a6493e53e7a72165dd233ef81c4a742a8c4f26f0887d7de87bebe45614.
