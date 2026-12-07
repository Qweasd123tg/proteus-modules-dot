# P6 exact candidate integration suite
A linked candidate is required. This runner does not build Core or edit any product source, fixture, test expectation or repository. Candidate source tree is `76d3b1b11888f8e7226f2fed774b6f40c483e6fb`; the original `df224f14a01ac24aaa480e3d6ebd897963753366` binary is rejected before starting anything. Use the linked build's **build-verification.json** (not the metadata receipt or short native.json); it must name the preceding tree, exact patch, successful Core library and CLI link, source verification, candidate ELF SHA and size. Supply that SHA independently from the build. The ELF SHA is checked again after the tests.

The runner performs two separate Linux localhost integration scenarios sequentially:
1. Strict owning HTTP shutdown of an active detached child while another Core and its identically named peer remain unaffected. Uses the pinned `pr15-owner-shutdown-oracle` atop pinned `pr15-owner-shutdown`. Requires actual Workflow cooperative callback, exactly one matching cancelled event, bounded HTTP ACK/exit, both A descendant exits before cleanup and B's own one normal terminal. No ordinary interrupt is injected into this scenario.
2. Same-process reconnect from `pr15-active-background-reconnect`, using the same exact candidate ELF. Dedicated fixture runs in fresh private scratch with a pinned verifier and peer source. Only the two expected provenance literals in the verifier's memory copy differ, not the checks or the fixture code. Tests two live sessions in one Core, closure of HTTP/SSE connections without killing Core, same session UUID and running generation after reconnect, one consumable normal interrupt terminal, later unaffected normal B completion, and normal exit.

```sh
python3 -B run.py --oracle "$STRICT_ORACLE/verify.py" --owner-fixture "$OWNER_FIXTURE" \
  --reconnect-fixture "$RECONNECT_FIXTURE" --cli "$CORE" --reference "$REFERENCE" \
  --storage "$STORAGE" --core-source "$CORE_SOURCE" --scratch "$PRIVATE_SCRATCH" \
  --receipt "$BUILD_VERIFICATION_JSON" --elf "$EXPECTED_CANDIDATE_ELF_SHA256"
```

Pre-create a private scratch directory. Requires Linux pidfds, localhost TCP, Python 3.11+, the pinned fixtures and helper/module binaries documented in the two original packages. No user profile or real provider traffic. Results contain no raw tokens, paths, runtime IDs or subprocess diagnostics. Return 0 only when both scenarios are GREEN, 3 for an observed shutdown contract regression when no infrastructure error occurred, and 2 if a build pin/fixture/assertion/infrastructure step failed. Even then separately report each scenario's available result. A GREEN covers these two invariants, not durable process restart, uncooperative child teardown, closing all P6 gates, or any other wave.

Prep verification: parsed all pinned Python sources, checked exact reversibility of the two literal substitutions and verified the known baseline digest is rejected before any receipt/file or process access. This is not a candidate runtime pass. Native baseline results live in the referenced original packages; this suite does not repeat those runs.

## Executed on the linked candidate
One new native run per scenario. Both GREEN, suite exited 0; see [candidate.json](candidate.json). The exact linked ELF is 100,737,448 bytes with SHA-256 `420161a6942d707d1caaad64289b61fe206d7258408cdfb63da35c6d296fab59`. Direct rustc ordinary Core library and actual CLI link both succeeded, with 1,079 exact source blobs reverified before/after. This was not a stock Cargo suite. The successful build-verification receipt was independently hashed as `194afdf7f7953c5f9c67f6cc7900c72b8b19632eabb54c59c6704bb3119fbb6c` before evidence packaging.

- A: real HTTP owning shutdown ACK, normal exit in the acceptance budget, Workflow cooperative callback, exactly one matching cancelled terminal in the parent event log, no regular output or surviving child/Workflow before cleanup.
- B: independent owner stayed live during A shutdown, then produced exactly one matching completed terminal after explicit release.
- Separate reconnect: live Core PID and session UUID preserved across dropped HTTP/SSE clients, active peer survived, normal owner interrupt delivered one terminal, and unrelated B completed.
- Baseline on the same strict owner gate was RED (no callback or terminal); ordinary interrupt was GREEN on that old ELF as observer control.

A successful test does not cover a new session becoming registered while shutdown is in progress, a dead or uncooperative worker, or durable restart. It is not a wave cutover or evidence to change defaults.
