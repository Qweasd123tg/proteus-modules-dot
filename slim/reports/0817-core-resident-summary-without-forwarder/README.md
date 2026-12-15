# ARCH172 Core: catalogue reads their resident summary directly

Delete the private `resident_session_summary` forwarding function. Both
the matched stored row missing its display count and the unmatched live
display-only row now call the existing publisher projection. That projection
returns the same `(0, None)` on a failed resident view, without constructing an
`anyhow::Error` solely to discard it. It still samples the same locked view
once and unlocks before rendering the preview. The full-history reader still
propagates the actual projection/storage error; the provisional preview,
archival overlap, source-checked title, aliases, roster sampling, workspace
selection, activity order, stored-row precedence, response serialization and
parent identity are unchanged. No new layer, wire field, or permissions change.
Two files, +9/-12.

## Exact Git evidence

Pinned Dot `fc067421ef723914f148fed53547196312bc2560` through #0816.
Seventeen stock/stack pairs pass strict apply, whitespace and exact reverse
checks (see `trees.log`). The old #0631 is not part of the stack, and #0693 is
the after-#0682 variant.

| Core origin | Before tree | After tree |
|---|---|---|
| Current `438d692256c7ba7816752ce707d71127a6ceed73` | `7b87982e7c0ffe4a26130b460ee4e1d23c0de52b` | `3f86f6e148dc1708661cea1683314a1a6c196d28` |
| Current +#0799/#0805/#0811 | `3bad96c9353cee72c2b949476b9c1cb3f3e3f9ca` | `f118cbacfdc480f7a1e0cb5d8a6a3c13572ae70e` |
| Historical stock `ef797c48ce4b10e39b821d90f50b45593b26ff4d` | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `ecddea07ef8b54d61910d105491bb7f8cf6a3677` |
| Historical compatible 67-change Core stack through #0816 | `4e0bbd934c1b4900cda6379dbb6973f48b8d6578` | `746a1d8334ab21d53305ee645a713ef80b9953cc` |

Root's independent checker repeated current and current plus pending Core
patches. The full-history/fault owners, preview serialization, DTOs and lock
are directly checked unchanged on each pair. No byte changes to any other file.

## Native route differential

Rust 1.100.1, warnings denied, compiled original source excerpts: session
catalogue response/roster merge, resident and full summary projections,
actual view lock, archive overlap, preview and serializer, actual
session/activity/cursor DTOs and UUID. Tokio was real; publisher construction,
stored/live fixtures, archive/storage I/O, alias resolution and final HTTP
response container were modeled. This was not a listener, a real storage
worker, a complete Core build or a whole-app performance measurement.

On bare, historical stack and current (separate native builds, both orders),
each side had 2,304 scenarios plus 2 paused activity/roster interleavings,
138 preserved errors propagated by full or stored reads, 54 advisory fault
defaults and 192 archive reads. The independent row/order oracle and exact
wire/trace agreed for all. Digest:
`6f9e90ec022933a1bfd87f8ff8b565efaa1b608b0784e4375ad12fa366176e52`.
Native unit harness: 3 tests per variant per order. Deliberately replacing
the empty advisory fallback with a title or changing strict full reads to
the advisory path loses the oracle. No real authorization/transport endpoint
test or PSS/latency claim. No repository remote writes.

Reproduce after exact dependencies are present with `python3 -B verify.py`,
`./run.sh current-before current-after archive-before archive-after bare-before bare-after`,
and the reversed order plus `negative-fault negative-full`.
