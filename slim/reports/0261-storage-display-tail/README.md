# 0261: Finish Storage tail reads in one place

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0261-storage-share-display-tail-completion.patch). Production +19/−27 (−8). Four reply constructions become one. Keep the final cancellation and locator checks in their original order; only JSONL still checks source stamps after them. No new writer lock, format change, or cache policy.

Two exact hunks and reversible Git blobs. Focused Rust 1.95.0 ran 48,384 differential cases across both Conversation feature modes. It exercised real file windows and stamps, actual final checks, and fixture readers for SQLite/Conversation and record decoding. Replies, full errors and traces matched, including cancelled reads, locator failures, stale tails and cache hits. Not a complete worker, disk recovery, or memory test.
