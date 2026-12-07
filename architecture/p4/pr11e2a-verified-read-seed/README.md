# P4 / E2a: Return the verified history of the committed chat

The matched private worker can read the committed chat's original
projection, not merely report who owns it. The request binds an exact saved
slot and independently known UUID. The worker checks the same committed
profile, both sealed parts and pinned receiving genesis under the existing
scope. A full semantic fold of the ordered audit corroborates the returned
resume state, including context/usage, without returning the audit or
auxiliary files. The whole typed reply is limited to 4 MiB. The binding and
request do not grant a filesystem capability or writer lease; historical
content can retain metadata which must not be treated as a live path.

Real separate worker runs on JSONL and SQLite matched the full returned
seed and binding against the original stock records and frozen authority,
including a fresh receiver process. A legacy sibling, mismatched UUID,
and mismatched profile could not return the migrated seed. Existing
observation and ordinary v2 sibling checks passed; donors and Control
bytes stayed unchanged.

Apply [Core contracts](patches/01-private-read-seed-contract.patch) after E1
Core `191c7e74a4c90df493f61b6dbb8f530f1275290b`, and
[Modules](patches/02-matched-worker-read-seed.patch) after E0b
`b8f668be1b5a531132450b4345b23d4744bdbc80`. Build the exact matched
worker with `private-owner-resolution` using the coordinated lock and
matching Core path dependencies. Run the [controller](checks/check-e2a.py)
with the previous exact E0b fixture, the new worker and its SHA-256 pin.
[Native receipt](checks/native-check.json).

This is a bounded read-seed proof only. It does not test the oversize path
in a real large history, attachment serving, Core application startup,
new writes, progressed receiver heads, or Desktop. The ordinary startup
route remains unchanged.
