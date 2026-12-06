# E2d7: immutable HTTP read on the same two native receiver fixtures

Prepared controller; no native or HTTP run in this lane. It reuses E2c1's
bounded real local HTTP/readiness routines, E2d3's byte/inode inventory
and E2d6's exact donor/receiver/golden checks. It never constructs a
session, reruns the producer, alters a saved profile, starts a model, or
sends a turn. There are no transport addresses from caller input: the
only accepted readiness origin is the witness's bound 127.0.0.1 endpoint.

The ignored E2d7 Core native witness gets only the E2d6 case (Init and two
saved locators), an independently pinned worker and its original synthetic
working directory, and a random one-run token. No terminal digest, expected
conversation, or prepared state is sent to Core. The controller checks the
entire retained state against the earlier independent fingerprint. It then
compares the public history rows and full public canonical conversation
projection (including source UUID, history revision, messages and model
context), exact bootstrap alias, roster, and reattach, twice on each
backend. This does not claim the HTTP protocol returns such internal-only
fields as stored usage or terminal bytes. A missing-token read must receive
401 and the ordinary sibling must remain hidden.

**Invocation:** pass the known matching input paths and SHA pins:

- `--case-parent`: the prior private E2d6 direct-worker run directory, still
  holding both original receiver fixtures and the separately persisted oracle.
- `--e0b-controller`, `--e2c1-controller`, `--e2d3-controller`,
  `--e2d6-controller`: existing exact Python helper files. In this stand
  these end in `pr11e0b-driver/check-e0b.py`, `pr11e2c-driver/check-e2c1.py`,
  `pr11e2d3-gate/check.py`, and `pr11e2d6-worker-test/check-worker.py`.
- `--core-elf` and `--core-sha256`: the E2d7 test ELF with the exact ignored
  HTTP witness and compile-time synthetic worker pin; not an installed app.
- `--worker-elf` and `--worker-sha256`: the non-test Modules worker already
  selected before the E2d6 fixtures were created.
- `--prior-read-proof` plus independently retained `--prior-read-proof-sha256`:
  the native-worker proof from those same two case runs. Its two state
  hashes must match the original golden files and its worker pin must
  match the binary. Each freshly reproduced pair of fixtures has its own
  state fingerprints.
- `--native-lock`: shared stand lock. Fresh per-test homes, temporary
  directories and session tokens are created privately outside the retained
  case. Only a count and summarized verification result are emitted.

**No-write boundary:** the only POST is a reattach to the already selected
alias, not a write operation. Instead of attempting operations that might
mutate data, the runner takes a byte- and inode-level inventory immediately
before startup and after shutdown, checks original case/oracle bytes, and
reports any existing lock-PID or SQLite SHM bookkeeping separately. An actual
no-write result does not assert that unattempted mutation requests returned
a particular status.

**Source-only route evidence:** in the E2d6 Core base, the selected-reader
branch in `app_server/http.rs` returns before ordinary dispatch on an
unsupported method or route. POST /send is guarded by `accepts_send()`, which
is false on `is_verified_saved_read()`. POST /send-async, events and the
Desktop history-page switch require a distinct `desktop_stream_enabled`.
In `app_server/http/state.rs`, this defaults to false and
`with_verified_saved_read` enables reads and reattach only; it requires a
token and no storage or session-store handle. Check that the final E2d7
private launch uses that builder without turning on Desktop streaming.
This static observation is not a live mutation rejection test, proof of
model-call counts, or proof of the normal CLI/Desktop path.
