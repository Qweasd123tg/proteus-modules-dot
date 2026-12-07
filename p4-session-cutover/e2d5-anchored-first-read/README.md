# P4 / E2d5: Restore the canonical first append from its stored expectation

The private Modules reader takes the exact saved slot and full session ID
under its bound profile. It reads the independently stored V2 expectation
from the original slot and verifies the exact recorded terminal before
projecting the first append. It does not accept a terminal digest from the
caller, substitute a latest head, or authorize a writer. The ordinary
open path and the V1/genesis readers are not switched to V2.

Apply 0001 on the E2d4 **production** Modules tree
`af50d936f5c5b13b2e76bfc95dc2ebf061fe1014`. Result:
`0f380074e91871cfb6051d223c6e54e86a482967`. The combined test-only
0002 includes the E2d4 native witness and layers on top of that result;
do not apply the separate E2d4 witness as well. Result:
`e8f1875dcba7d6c6a82f4327fc3ace205d53ad73`.

Built the exact non-test library and test binary with the Unix
`private-owner-resolution` configuration and pinned offline Core
dependencies. Three focused tests passed. The canonical-read test used
real RecordStore Finish on disposable JSONL and SQLite source fixtures.
For each backend it checked that the expected receipt existed before
the terminal commit, then used two fresh observers to restore identical
history, revision and last-turn attribution from storage, without
passing terminal data. The genesis reader refused the converted slot;
the ordinary sibling remained readable. The two control tests cover
the one-way owner transition and exact profile selection.

This proves internal storage behavior with a canonical synthetic
appended turn, not Core-generated terminal bytes or ordinary
CLI/HTTP/Desktop startup or continuation. No installed product changed.
