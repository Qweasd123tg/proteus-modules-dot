# A pending HTTP usage read need not own the live session

Fresh Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; checked against Dot `293d68cd2c7b8d22fc6d37f5dc332baa28683a08`. The new Core merge brings separate closed-session deletion and catalog/title cache work. This change does not touch those changes, change storage protocol/capabilities, or count a previously upstreamed fix.

`GET /usage` and `GET /usage/latest` resolved the live session and borrowed its store while awaiting the blocking usage projector. Removing that session from the registry did not allow the last AppServer reference to disappear until the queued read resumed. The response needs the selected **store** (including its service/handles), not the full runtime and session view. The live branch now clones that store once and drops the AppServer before waiting; the cold branch moves its newly opened store into the worker instead of cloning its descriptor. The crate-private projection takes the store by value. The public usage snapshot and slash-command still transfer one store clone to the worker, as before.

Existing session address checks, route/worker selection, error propagation, absence/null handling, usage computation, bytes encoding, and metadata retention are unchanged. This does not release storage or cancel an admitted read when the last live session handle is dropped.

## Native witness

Built Core library tests in release-independent test profile using Rust 1.95.0, `cargo test --frozen -j1 -p proteus-core --lib --no-run`. Local JSONL session-storage and reference workers; authenticated in-process HTTP router (not an external socket), synthetic session and journal, no provider or network. For baseline, apply only the test hunk to the exact base; for candidate, use the whole patch.

The existing pending-analysis ownership test is extended to the two usage routes. A current-thread runtime has exactly one blocking worker. The test admits a read while that worker is occupied, polls it to Pending, removes the session handle from the registry and checks it via a weak reference before releasing the worker. It verifies the eventual body against the preceding live read and a subsequent cold read, the journal bytes unchanged and the session not re-registered. Checks that exercised the data/status/bytes first are not replaced by a timing threshold.

Two additional native regressions target an older vs newer usage observation including last-tie, zero tokens and unavailable usage, and missing/unknown/ambiguous session addresses. Whole-product memory/PSS, response latency and how often this overlap occurs were not measured. No switch-off or loosening of isolation or authorization.

Observed results: initial stock witness stops at the first affected route: the earlier analysis route passed, then `/usage` kept the owner alive and failed the weak-reference assertion (0/1). Patched witness covering all three routes passed 1/1; both additional stock and patched projection/addressing regressions passed 2/2. Clean separately built test ELFs, local workers. The patch also applies after W132's independent slash-command error-output change. `git diff --check` passed.
