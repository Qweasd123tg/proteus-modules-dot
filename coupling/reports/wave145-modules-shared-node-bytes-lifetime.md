# Release the encoded JSONL history block before building its typed projection

Target: Proteus-modules `da2899f32b4f15811c509d261d78d6f4717ea643`; Cargo.lock Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Dot compared at `d52ce43d2ec62e43c2f03190f173887729f2b9a6`. The same patch applies standalone or **after** #0520 (its path reuse is independent; use that order).

On a shared-node miss, NodeCache reads bounded bytes from the node file, authenticates their hash, and parses an owned JSON tree. Projection then constructs canonical messages and their shared-block fingerprint from the tree, not from those file bytes. Previously the original byte vector remained live throughout projection so its length could be added to the cache budget. Save that original length and drop the buffer before projection. The digest, parsed shape, checks before admission, node limits, link order and original-byte accounting remain unchanged. No new caching or protocol change.

Actual bounded file reader, digest, NodeCache, sequence reader and pinned SharedJournalBlock::decode with real temporary files. Isolated native Rust 1.95.0 on synthetic text fixtures; pinned canonical message/part declarations restricted to the text/reasoning payload variants, not a full build of the contracts crate. No full Cargo suite, session process, IPC or GUI. The allocator measured **additional peak live requested heap during one block read** (input fixture strings/bytes dropped before measurement), not resident/PSS and not summed allocation requests:

| Encoded node size | Cold read before → after | Second read before → after |
|---:|---:|---:|
| 5,380 B | 87,965 → 79,773 B | 233 → 233 B (hit) |
| 1,052,932 B | 4,272,029 → 3,201,799 B | 233 → 233 B (hit) |
| 5,124,356 B | 18,706,333 → 13,564,679 B | same as cold (larger than the 4 MiB cache) |

Retained heap after each read was unchanged. Fit/no-fit, mismatched digest before malformed JSON, replaced/missing files, and malformed message errors were checked. 8 chain lengths, 16–257 messages, validated raw and typed results, fingerprints, link order and cache byte counts for cold, warm and never-admitted runs. Exact byte quota boundaries and the 256-node cap were exercised. Without and with #0520, native checks passed 3/3 before/after; metered checks passed 4/4 before/after. External dependency versions checked against Cargo.lock; rustfmt, standalone and stacked git apply --check/reverse passed. These fixtures do not establish how often a real user session reaches the shared-node path.
