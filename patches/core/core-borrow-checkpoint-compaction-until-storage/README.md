# B70 Core: one owned compaction report only at checkpoint persistence

Exact owner `5f47abc619b0086c0a09ab52d82eb2e65f59977a`.
One source file `crates/proteus-core/src/core/runtime/checkpoint.rs`.
Apply `candidate.patch`.

The checkpoint finds the latest changed report after its already-recorded
boundary. It previously deep-cloned the report for local code that only
tests whether it exists, and cloned it again when handing it to storage.
Keep a borrowed reference until the real persistence path needs a copy.
The cumulative checkpoint acknowledgment retains its unchanged, original
reports. In-memory checkpoints and rebase rejection no longer copy this
payload. No guard, validation, ordering, error, mutation, or wire changes.

`run.sh` compiles exact before/after TurnHistoryRecorder, real prepare
and steering normalization, real HistoryCapture from session-semantics,
and real typed contracts. The only storage boundary is inert: it captures
the checkpoint call and revision order rather than sending a request.
4/4 tests, including 30 paired acknowledgment/storage-argument bytes,
state, and error-priority outcomes. The matrix covers the newest changed
report before an unchanged tail, already recorded reports, absent reports,
in-memory and stored paths, stale CAS vs malformed binding, count rollback,
duplicate binding rebase rejection, a write failure, initial revision read
failure, and failure after accepted storage. Two imported upstream tests
cover compaction identity and steering history. No tools execute.

Ten metered pairs include one synthetic latest report with 1 MiB summary
and 1 MiB metadata text. Input allocations are outside the meter:

| Checkpoint scenario | Peak requested bytes above entry, old → new |
|---|---:|
| In-memory | 2,100,607 → 2,842 |
| Typed storage handoff succeeds | 4,198,140 → 2,100,375 |
| Duplicate binding rejected in real rebase | 2,099,847 → 2,082 |
| Inert storage rejects write | 4,197,768 → 2,100,003 |
| Inert storage accepts, post-write revision read fails | 4,197,832 → 2,100,067 |

Each of these removes 6 local allocation requests. The same output/data
remains retained. Other control cases eliminate no report copy; the bridge
measured 232 fewer requested bytes with the same request count. Figures
are requested Rust heap bytes, not process memory, product latency or
a real transport benchmark. No whole Core/real storage/Portable run.

`coapply.sh` strictly verifies stock, both orders with B48+B53, and
the full b70start Core queue tree c5b54f1e60215c231a28764dddd8516da9e1161b
→ 362def77ba159ded93ed6f31026d9ed06a39374c. No source/queue modifications
or publication. The ~2.98 MiB temporary native executable was removed.

Применение: git am 0001-core-borrow-checkpoint-compaction-until-storage.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 0b86ccfba675882b1b576f8bcbe96d45760b3604
Дерево: 63474b61bd1395231c8ebe9c4357a006b2ff9b2f
