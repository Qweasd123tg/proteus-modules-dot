# P6: explicit owning HTTP shutdown — native acceptance gate
Runs the existing two-owner process fixture from `p6-long-resources/pr15-owner-shutdown` (three fixture inputs hash-checked), without changing its files or product source. Its independently verified child pidfds, real Workflow marker, isolation and normal B completion checks remain in force. The earlier live Core client reconnect/interrupt test is a separate invariant and remains unchanged.

Two real Core roots each start their own detached, held child at the same logical peer name. Before any A fixture cleanup a strict pass requires owning A localhost HTTP `/shutdown` to acknowledge, exit with status zero within 5 s **in total for ACK and exit**, and its real leaf Core and Workflow process to be gone (existing additional pidfd probes, <=1.4 s per process). A must observe cooperative cancellation in the very Workflow PID that entered, have no normal output, and its parent event log must contain exactly one terminal event: cancelled for the role and child-thread UUID with which it started. B must survive, list its original running generation, finish only after release with the expected result, produce exactly one matching completed event and shut down cleanly. B must not observe cooperative cancellation. The time limits are fixture acceptance deadlines, not measured performance improvements.

## Controls on the same native build

| native action on A | result | Workflow cancel marker | matching A terminal | matching B terminal |
|---|---|---|---|---|
| explicit owning HTTP shutdown, without interrupt | RED (3) | absent | 0 | 1 completed |
| ordinary explicit interrupt + wait, then clean HTTP shutdown | GREEN (0) | present | 1 cancelled | 1 completed |

One actual two-owner run per row. Exact source tree and executable hashes are in the JSON outputs. The normal-control wrapper adds just one closed fixture command for interrupting its own fixed peer. It does not manufacture the callback/terminal event. This positive control proves observation works on the real runtime; it is **not** evidence for fixed shutdown. No candidate binary was tested in these records. Do not change the hard GREEN predicate or accept a nonzero return as a passing fix.

## Repeat

Use the parent architecture branch's original two-owner fixture and its reference, storage and Core helper files (pinned by SHA). Pass the source tree and ELF SHA supplied independently by the build and its build receipt with `tree`, `elf_sha256` and `bytes`. Precreate a private writable scratch directory. Needs Linux pidfds and localhost TCP; no model credentials, remote service, UI or persistent user state.

```sh
python3 -B verify.py --fixture "$OWNER_FIXTURE" --cli "$CORE" --reference "$REFERENCE" \
  --storage "$STORAGE" --core-source "$CORE_SOURCE" --scratch "$PRIVATE_SCRATCH" \
  --receipt "$BUILD_RECEIPT" --tree "$EXPECTED_TREE" --elf "$EXPECTED_ELF_SHA256" \
  --action owner-shutdown
```

Use `--action explicit-interrupt` for the separate positive control. Exit 0 is GREEN **for that action**; 3 is a completed observation failing the contract; 2 is infrastructure/input failure and must never count as the expected RED. No raw tokens, profiles, logs, process IDs, child UUIDs, host paths or endpoint addresses are emitted in results. The event sink is the parent's append-only event log for this test, not a durable session/restart receipt. Does not test multiple sessions in the same root, uncooperative workers, desktop, close of a client socket, cross-process recovery or a full wave/cutover.
