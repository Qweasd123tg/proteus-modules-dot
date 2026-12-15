# ARCH168 Core: one partial display-page rule

The two append routes independently checked whether the final page was
partial and removed its row count from the manifest. `Section::take_partial_tail`
now owns the check and the matching row-count update. A tail at or over either
the row or normal-byte budget stays sealed. Append from stored transcript data
still reads and decodes the old partial body, checks its count, and writes
source-bound content. Extend from verified canonical rows still rebuilds
that tail from the provided slice without a separate read of the old body.
The unchanged publishing layer can still read a content key to avoid sending
a duplicate payload. Empty changes, structural validation, cache format,
packing, journal source ownership, startup recovery and authorization are
untouched. One production file, +14/-14; the gain is one rule, not LOC or a
measured runtime speedup.

## Exact git proof

Dot `b25d0dad87d4e419063b4a9e95d3c841f66ae065` (#0792). One forward
patch, checked in both orders with all compatible series and reversed to the
original tree using isolated object directories and indices.

| Core source | Before tree | After tree |
|---|---|---|
| Current `b00b00efedafc216cdb7c4b710fc97f735f66b6b` | `6c42113b99c2c32771814ccf1cfa6a7585bc8db5` | `e1baa57b110e99fa585441f987d6d65aa5b75ee6` |
| Current plus #0786 and #0790 | `18ece7a699979f7eef2821a3dc76bb3313ddf203` | `7489a8bad52b7887004e4c92a7afb2b820489c97` |
| Historical `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, stock | `7e4105b1da86c30c3c30a412655f1aa1198f7faf` | `19197d8506052eb6fe1f6c5f66b0e4afaa9424e8` |
| Historical exact 63-change Core stack through #0792 | `6243be9de02d7628ffa7a41e3f90546bde9fe2a7` | `8baca55d11a71224593a3c40fc7e9472321e3567` |

`verify.py` and `trees.log` contain 31 reversible matrix entries including
optional hook/profile/catalog fixes, and verify every native source input
against Git. No #0631. Both current variants have the independent root
checker receipts `latest-check.log` and `current-plus-check.log`.

## Native differential

Compiled under Rust 1.100.1 with `-D warnings` and cached dependencies; no
Cargo build. Both revisions and all checked stacks have byte-identical page,
pack, JSON size and content fingerprint source and matching content
read/write function slices and budget constants, so two exact native
extracts cover the relevant routes at both pins. The fixture injects
in-memory transport replies with a source tag, not a live Storage actor
or backend. Core's real page and pack implementations, its exact content
cache boundary functions, and canonical digest/size logic run natively.

All 5 existing unit tests passed for each side in both orders.
266 append/known-extension scenarios per side included zero work, row
boundaries around 50, actual 4 MiB-1/4 MiB/4 MiB+1 pages, missing or wrong
stored content, wrong cardinality under a valid etag, inconsistent headers,
serialization refusal, stale-source write refusal and packed pages.
Both sides produced 16 refusals, 434 read and 356 write requests in the
differential operation traces, and 67 successful manifests with packs.
Readbacks of successful manifests matched the exact source row order.
Framed manifests, decoded-row hashes, and ordered requests with source tags
and value digests matched exactly:

`d361a884b0d106d026ecc716f0b1d1fa35ddc81af827f0b498661059323b2650`.

The fixture caught two negative changes: treating a byte-budget-equal page
as partial, and forgetting to update manifest row ownership.
Reproduce with `python3 -B verify.py`, `./run.sh stock chosen` and
`./run.sh chosen stock negative-byte negative-rows` on the pinned workspace.
No end-to-end startup, writer-lease, protocol, HTTP, UI, RAM or timing
claim. Only temporary native outputs were removed; no remote writes.
