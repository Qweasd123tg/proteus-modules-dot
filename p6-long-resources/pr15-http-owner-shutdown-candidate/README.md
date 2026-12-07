# P6: cooperative stop for detached helpers at explicit HTTP process shutdown

Candidate only. Baseline Core tree `df224f14a01ac24aaa480e3d6ebd897963753366`, candidate `76d3b1b11888f8e7226f2fed774b6f40c483e6fb`. `core.patch`: SHA-256 `d70bc4f2ff4d2b03d2597123605b7e4f4aae511e96ce410cfd357977c579eea0`. Exact Git index replay forwards and backwards succeeds, syntax formatted with rustfmt. A source patch is not a linked Core nor an observed change in behavior.

Only explicit owner HTTP `POST /shutdown` and its typed request route invoke this drain. Capture current registered server handles, close their existing run admissions, then cancel active collaborations through the captured original host and handle. Match the controller session, its Notify identity, logical path, record sequence and generation before observing the existing monitor. Do not call wait_agent twice, drain a completion, delete an owner, or claim a durable event or any particular terminal result. Existing non-HTTP AppServerHandle shutdown, connection/SSE loss, session rotation and session deletion do not perform the new process-owner quiescence.

A single 5s budget covers all collaboration cancel+monitor futures, not existing close_runs / whole HTTP shutdown. On timeout, unobservable in-flight attach or generation mismatch, the owner still shuts down but the command result is an error (unless connection already closed). A pending launch receives its existing interrupt-on-attach marker; no completed work is fabricated. A new session registered after the snapshot is outside the guarantee. No process-wide launch admission fence. No child/other process, protocol version, permission, default configuration or durable schema changes.

Included tests (not run by patch author):
- owner_shutdown_stops_only_its_attached_generation_without_taking_the_result
- owner_shutdown_does_not_report_unattached_reservation_as_settled

To reproduce the native before/after gate, use the exact existing two-owner p6-long-resources/pr15-owner-shutdown fixture and a newly linked, checksum-pinned candidate ELF, observing A's cooperative marker, parent cancelled terminal, physical exit of both A descendants before cleanup, B alive with same running generation and later normal completion. Include HTTP disconnect control and normal interrupt. Do not reuse an older ELF as the candidate.

`python3 -B verify_native.py --baseline-fixture PATH_TO_PR15_OWNER_SHUTDOWN --build-receipt EXACT_BUILD_JSON --cli CANDIDATE_ELF --reference REFERENCE --storage STORAGE --core-source CORE_SOURCE --scratch EMPTY_SCRATCH` reuses the checksum-pinned two-owner test, with additional required assertions for the worker's cooperative marker, cancelled status exactly once and the original child thread identity. Requires a real candidate receipt (`tree`, `elf_sha256`); refuses the known older executable before running it.

## Independent verification

The exact patched Core test target typechecked: 1079 source blobs checked,
0 errors (5 warnings). This ran rustc metadata only and made no executable.
Two separate **executed native controller tests** in the
[controller fixture](../pr15-shutdown-controller-tests) cover old-generation
observation, keeping the result queue intact and an unattached reservation.
They compile the candidate controller body, not the HTTP application;
their host callbacks are synthetic. A separate
[real HTTP acceptance harness](../pr15-owner-shutdown-oracle) has a strict
red stopped-owner result and a green ordinary interrupt on the old ELF.
The exact linked candidate subsequently passed owning shutdown and same-Core reconnect in the [native integration suite](../pr15-shutdown-native-integration). Concurrent new registration during shutdown and durable recovery remain open. Do not switch defaults.

```sh
sha256sum -c SHA256SUMS
git read-tree df224f14a01ac24aaa480e3d6ebd897963753366
git apply --cached --check /path/to/core.patch
git apply --cached /path/to/core.patch
test "$(git write-tree)" = 76d3b1b11888f8e7226f2fed774b6f40c483e6fb
```

Use a disposable Git index/worktree for the commands above.
