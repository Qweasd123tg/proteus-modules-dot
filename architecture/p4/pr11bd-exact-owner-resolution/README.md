# P4 / PR11bd: Resolve the exact committed session and check the old binary

The private lookup starts from the trusted stock storage scope and exact
saved identity. It positively distinguishes an unmarked original session
from a verified commitment, without listing the catalog or choosing a
replacement. An ordinary materialized slot that has not written its first
journal row still qualifies as legacy. A committed slot requires the journal,
exact profile file, separate effective-profile fingerprint, full role chain
and permission mode; a file-only BC fixture does not suffice. It checks both
sealed artifacts and the actual SQLite receiver's quiescent initial tip under
the corresponding physical locks. Returning this observation does not grant
write rights, start a listener, or install a new ordinary launcher.

Six native tests passed, each for JSONL and SQLite. The separately compiled
[pinned prior worker](checks/native-compat.json) also actually ran over its
stdio protocol for each backend. It successfully opened, acquired and
released an ordinary neighboring session; the marked session's Open and
AcquireWriter both refused on the unknown Control ownership field, leaving
its donor files and ledger unchanged. This is not a downlevel catalog or
whole-app rollback test.

Apply [the patch](patches/01-exact-owner-resolution.patch) after exact BC Modules
`ff930c8822287971f698a164233d1777e533c490`, then build the matching
`session-storage` libtest with the coordinated BC dependency overlay.
See the [native receipt](checks/native-check.json), the optional
[old-worker controller](checks/check-old-worker.py) and the
[next Core ingress](next-http.md). The current proof is initial-tip only.
Ordinary Core/CLI and Desktop have not switched.
