# Session storage: cache owns its eviction queue

Previously State carried the summary and prefix maps and their two separate eviction queues. Adding entries used a shared helper, but session deletion edited four fields to clear the two caches. Both depend on callers remembering the queue invariant.

A private cache type now owns insertion, refresh, eviction and removal for each of the two independent caches. Session deletion still clears both, but no caller can forget the matching queue update. The unused forwarding method for prefixes is gone. The 1,024-entry bound, refresh order, reopen, audit, on-disk rules, writer ownership, and protocol are unchanged. No new crate or dependency.

Base: Modules `0debbc8c8fdaee35da3306ce23794675bbb316d5`. Indexed application and reversal verified.

Run `cargo test --locked -p session-storage -p proteus-session-storage-module`: 124 passed, one ignored. Checked refresh/eviction at the exact bound, removal of the matching queue entry, SQLite/JSONL recovery, delete/recreate fencing and actual worker restart/IPC tests. This is not an elapsed-time or memory claim.
