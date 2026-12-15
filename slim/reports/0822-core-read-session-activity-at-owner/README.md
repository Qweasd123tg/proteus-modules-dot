# ARCH173 Core: activity is sampled by the live session

Remove the HTTP state's unused receiver-only `activity_for_server` method
and its forwarding free function. The existing activity reader moves to
`AppServerHandle::current_session_activity`, shared directly by session-open
acknowledgements, config/context reads, session catalogue rows, and SSE
activity publication. The existing public `session_activity(ids)` remains.
Opening and config projections no longer receive HTTP state they did not
use for admission. The opening acknowledgement still checks the directory
and reads the workspace before activity, after the original admission and
lifecycle decisions. Config still projects, conditionally rearms, then
samples activity. Every sample still reads running IDs, pending approvals,
and pending input in that order, releasing each lock before taking the next.
No change to resolution, storage, permissions, ACK fields, publication
timing or cancellation. Seven files, +21/-28 including call-site-only test
changes (five product files, +17/-24).

## Exact Git proof

Dot `42a13169e9ef5ddc6e0478a7ea96c93a58e5c202` through #0821;
18 strict apply/reverse pairs verified, no #0631. The independently compiled
historical stack includes #0817, and #0693 is the after-#0682 variant.

| Core source | Before tree | After tree |
|---|---|---|
| Current `438d692256c7ba7816752ce707d71127a6ceed73` | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `cc0c7ada6df1b044010fcf1bb1108b75d483472d` |
| Current +#0799/#0805/#0811/#0817 | `f118cbacfdc480f7a1e0cb5d8a6a3c13572ae70e` | `b868a5d25bacd91eea2bf2cbf175fbf075c87af8` |
| Historical clean `ef797c48ce4b10e39b821d90f50b45593b26ff4d` | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `927ba42c476199bcc55c45682d5c931e19a929cb` |
| Historical full 68-change compatible Core stack through #0821 | `746a1d8334ab21d53305ee645a713ef80b9953cc` | `9abb248591551a1ee1839b5fbd79256eea048ffc` |

The independent root checker tested fresh current, current plus pending
patches, and historical clean. Byte checks preserve the running/pending
workers' method bodies, session binding/registry, and the wrapped
new/resume admission branches for each tree. No original repository writes.

## Native differential

Rust 1.100.1 with warnings denied. Original snippets compiled: the shared
activity sampler, the real three lock reads, config query/scope and
projection ordering, opening ACK, the read-side assignment expressions from
catalogue/context, and SSE payload/publication/frame ownership. Actual Tokio
mutexes/broadcast, serde/UUID/DTOs. The runtime state, locks' contents,
catalog and routing envelope were synthetic. This does not run a live HTTP
listener, real provider/worker, authentication or the full Core test suite.

For each basis (current, current plus pending, historical clean, historical
full) per variant/order: 1,710 successful route results, 18 exact
missing-directory errors, 143 pause-and-update interleavings proving
snapshot order, 3 dropped pending sends with no event, and 3/3 native
unit-harness tests. Wire and effect trace SHA-256 for all 16 runs:
`aeefd75a5383b3ef9d7347c9309ee3c82bce64cdf00414cfbb5f88a9d446b4c4`.
Negative controls that sampled approval first or sampled activity before
the opening directory check both failed. No RAM or speed claim.

Exact artefacts: `candidate.patch`, `trees.log`, `deliver.sha256`.
Reproduce Git proof with `python3 -B verify.py`; run `run.sh` with the
current, current-pending, bare and archive source labels in either order.
Temporary indices and binaries were made in /tmp. Separately, eight owned
idle duplicate second-run traces were safely deduplicated in place,
freeing 4,325,376 allocated bytes while preserving all paths and checksums;
see `regenerable-traces.json` for the original timestamps and restoration.
