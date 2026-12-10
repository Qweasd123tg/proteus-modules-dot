# Core: retire the previous completed transcript outside the session-view mutex

Pinned Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`, Dot inventory `7062d247a1e440b81baaac73bd2a8c5e2ee8512e`. Applies unchanged both directly and **after #0730** (prior patch verified by SHA-256). One patch, no upstream writes.

At runtime attachment and turn finalization the old `Result<Arc<CompletedTranscript>, Arc<String>>` was assigned over inside the common session-view lock. If it was the last owner, the thread freed all of the completed transcript's rows and their contents before any other session-view reader could proceed. Map the new success/error exactly as before, install it with `mem::replace` while holding the same lock, unlock, then drop the previous owner. Progress/sequence changes, the keep-unstarted-input early return, formatting of errors and live runtime binding are unchanged. Replacement still frees synchronously on the initiating thread. Refresh already has a separate `expected` owner; no change was needed there. This does not change storage, subscriptions, or event contracts.

## What was verified

- Pinned production attachment and both finalization methods, pinned progress finalizers, the real completed-transcript struct and real Contracts transcript rows, using a small mutex/publisher shell and synthetic state. Rust 1.95.0, native. **2/2 tests on the base and 2/2 on top of #0730**.
- **96** combinations of the three operations, old/new error or success, active turn, submitted-but-unstarted input and independent retained old owner where applicable. Observed sequence, history/error, pending input, display progress and runtime association were identical and matched independent expected states. An independent owner still saw its previous rows.
- A separate writer thread replaced **4,096 synthetic rows**. A test allocator paused the normal destructor at deallocation of the first old row's text; a reader attempted `try_lock` concurrently. On each of all three replacement paths, baseline: **reader unavailable**; candidate: **reader available with the already-complete new state**. Both end states identical after writer completed. No timing threshold used as proof of an improvement; a 5-second watchdog only prevents the fixture hanging. No synthetic delay exists in production.
- Forward/reverse diff application, `git diff --check` and Rust formatting checked. Full application, GUI/SSE load tests, latency and PSS not measured. This shortens the potential critical section; it neither removes deallocation itself nor reduces the bytes owned by a history.

Prepared stand: `python3 w166-core/verify-release.py core w166-core/ready.patch w162-core/ready.patch w145-core/candidate.jsonl rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc`.
