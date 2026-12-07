# P4 / E2d13: Reopen from a persisted later commit

An opt-in RecordStore callback retains the exact expected successor
before inserting its terminal. It carries the same stock fence,
the actual already opened receiver root and verified attempt. Recording
this expectation does not announce success. A fresh guarded stock
and receiver pair verifies the exact persisted expected head and
the entire ordered seal before promotion. There is no auto-retry of
the turn or latest-head substitution. A stable read uses the selected
old address and UUID, not a receipt supplied by the test reader.

Apply 0001–0003 on the E2d12 Modules production tree
`cc8a0cc3807caf7485aae2f49d1aa6f5964c4f33` for
`6af8b7a611052ca46fb39a07db38f3290807e3e9`. Optional 0004 adds
the combined native fixture overlays for
`63c961c78b1455b7d58a56d32b829969ff920c53`.

This is a separately verified local success-only append path,
not an installed writer or automatic reconciliation after a crash.
It intentionally reacquires the pair of guards between Finish and
promotion; both are kept through proof and CAS, not held continuously
across these phases. It does not change the default writer or stock
path and does not claim one global verification pass or lower latency.
The positive fixture advances a V2 donor to confirmed V3; it does not
certify full ordinary runtime, Desktop or subsequent V3→V3 turns.

The exact non-test library and native test binary built. Five focused
tests passed. Each converted synthetic JSONL or SQLite case retained
the deferred expectation in the real stock Control during normal
RecordStore Finish. After closing the writer it verified the physically
committed successor under both new fences and persisted the accepted
seal. Fresh observers then recovered the same six canonical messages
from disk without a caller-supplied receipt. Three prior first- and
second-append regressions also passed.
