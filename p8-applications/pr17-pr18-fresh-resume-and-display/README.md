# P8 / P9 — validate both resume modes and preserve durable results

**Fresh Core** `b657bfd7cbf9f11ad3853893392ffa1afe95f492`; **fresh Modules**
`ecb475ea49769dac060123b209f2fa4f4916dc21` with its original locked Core SDK.
This is a native Core libtest and real storage worker test, not a desktop
window or a full Portable.

Apply the [SQLite metadata regression patch](https://github.com/Qweasd123tg/proteus-modules-dot/tree/c3783c9e118fc852a1595cbfcfd2b2831f65373d/p9-cutover/pr22-fresh-matched-sqlite-metadata)
first (exact base tree for this patch `dfb6f65a555c3af3924b79d7d2fcb7402ca71dba`).
Apply the single combined patch here next; the exact result is tree
`b4f197e5e6434ffa43761ee120110e6a42bf07ac`. This is a focused rebase, not a
replacement for the entire earlier independent architecture patch stack.

## What was addressed

1. A session can finish opening without an early immutable `History` page when
   the worker supports display tails but the cache is absent or stale. The
   stricter test checks successful `SessionOpened` for the right session,
   verifies the exact expected rows and waits for authoritative revision-bound
   snapshot data, without any journal writes. No fake cursor is introduced.
   The legacy/no-tail branch still requires the old initial History page;
   a failed launch still cannot register the session.
2. Late history publication is serialized with shutdown/rotation. Read and
   projection work still happen outside the admission lock. If closing wins,
   the old view is left untouched and pending readiness receives a bounded error.
3. A presentation failure is reported independently and cannot discard an
   already accepted turn result. Cleanup, prior-run ordering and terminal
   waiter signals are retained.

With the fresh exact paired worker: **18/18** (7 history, 9 startup, 1 accepted
result despite display failure, 1 SQLite settings). Details and reproducible
test filters: `native.json` and logs. No change to the public wire schema,
file format, P4 graphics or release status.

The same three streamed-resume tests were repeated with the older verified
83d532b worker as a narrow legacy preview control: 3/3. This does **not**
establish support for updating settings on a mixed fresh-Core/old-Modules
installation. The two-mode history witness verifies the server's typed
subscription snapshot; no GUI rendering was tested.
