# Core: project live and stored history through one analysis path

Core base: `1e1c496c7ae067bdcf61ea82ac1e6401d07386eb`.

Previously both branches of the HTTP analysis handler launched their own
blocking task to load and project a session journal. Both now supply the
store to one blocking projection path. Active sessions reuse their existing
store; unopened sessions are opened inside the blocking task. A live session
without storage still fails without a cold fallback.

No changes to session resolution, authorization, journal ordering, storage
boundary, selected turn, layout of the response, or mutation semantics.
No new public API and no performance claim.

Apply with `git apply --check core.patch` then `git apply core.patch`.
Stacking with #1134 in either order gives the same tree. Native run:
`python scripts/test.py -p proteus-core --lib`, with the real reference and
storage fixture workers. The HTTP suite checks live and durable cold reads
without registering or starting another session.

818 native Core tests passed standalone (3 ignored), and 106 HTTP tests
passed with #1134. This includes live/cold routing, detailed journal
projection, and the compact hook diagnostics fixture when stacked.
