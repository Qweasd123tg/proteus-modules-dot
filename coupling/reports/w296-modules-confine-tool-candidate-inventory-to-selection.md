# Tool selection owns its inventory; model request preparation owns only its chosen tools

Proteus Modules `f01caab3a939fe7ba415e4a6e95f6d6478331cdb`; target Dot parent `e587130ee0fa0889831866f1a0befc816fc2e388`.

Before: ordinary coding workflows retained the entire host selection snapshot until after history copying, the context-preparation callback, validation and telemetry. Only tool selection needed the candidate inventory (names and safety classes, **not** full schemas). Now the private selection helper prepares the same visible tool list and synthetic discovery controls, and returns the selected output plus a boolean. The candidate allocation is no longer owned by request preparation. Still one host selection, same request context/phase, planning filter, hidden-name/collision checks, normal policy checks on invocation, error order, instruction order and metadata. No public ABI or Core policy changes. Core actually emits these compact candidate rows in `crates/proteus-core/src/core/workflow_host.rs` at `1f2dd17e`.

**Local allocator result:** untouched request history of 1 MiB, 0–2 direct tools, variable synthetic candidate inventory. Allocator tracks additional requested live heap bytes above entry to native `request_from_state`; the inert host copies the preparation input and returns unchanged messages. This is not whole-application peak or idle RSS. At the context callback, single-loop:

| Candidates | Before | After | Difference |
| ---: | ---: | ---: | ---: |
| 0 | 1,051,332 B | 1,051,332 B | 0 |
| 16 | 1,068,796 B | 1,067,974 B | 822 B |
| 256 | 1,081,432 B | 1,067,974 B | 13,458 B |
| 4,096 | 1,288,048 B | 1,067,974 B | 220,074 B |

Within the same 1-MiB-history fixture the peak for the whole request-preparation call also falls by these amounts (at 4,096: 3,405,877 → 3,185,803 B). This does not avoid creating the inventory in the first place. Actual small tool sets should not be expected to show a perceptible PSS change; no desktop or network benchmark.

**Checks:** native coding-workflow 140/140 per stock, patched and stacked variant (139 checked-in tests plus one instrumented probe); 216 independent fake-host cases (3 variants × 4 inventory sizes × 2 histories × single/plan/review × 3 repeats). The probe checks preserved history, exact tool names/order, selection metadata, planning/review behavior, one selection, zero second visibility queries, no executed tools. No real agents, credentials, provider connections or full workspace builds. Strict clean apply and stacked reverse check. Stack includes #1421, #1429, #1432, #1435, #1439 and #1445; no claim that every unrelated Dot patch was composed.
