# SQLite: verify checkpoint digests without allocating their text form

Modules `88752e1cf65040e5c4753a39fc2e8d2ee151ebba`; pinned Core contracts `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; reviewed Dot `30377079b6aed3f9315394427aa6c5fa08c480e5`.

A verified SQLite checkpoint already contains the lowercase SHA-256 string. Restoring its fold (used for projected display and writer recovery) or reading its usage directly previously formatted another 64-byte string to compare with the stored one. The writer still persists the exact same string. Both readers now compare that stored text with the digest using the existing RecordStore comparator. The digest inputs remain the session UUID bytes, little-endian sequence, and the complete payload, in that order. Sequence and SQLite column type are still checked before hashing; lowercase format, exact length, every byte, and the revision/owner tests are retained. No public API, DDL, limits, locks or error handling changed.

## Targeted native evidence

Rust 1.95, real rusqlite and ring pinned against Modules Cargo.lock. Exercised exact production `save_checkpoint`, `bounded_json`, `restore`, `usage`, RecordStore payload/checksum helpers, and the exact Core usage DTO including a request row; the fold and suffix record decoder were inert local fixture types. No network or live sessions.

- 4/4 tests in each arm (stock, standalone and stacked on the projection edits through #0815). 145 differential output rows identical. Each position of each checksum changed independently; wrong length, uppercase, non-ASCII, wrong SQLite type, stale sequence, wrong owner, missing checkpoint and invalid suffix all remained rejected. Valid suffix updated the returned usage.
- Native writer/reader cross-check: stock → patch, patch → stock, stock → stacked patch each recovered the expected two projections. Reading never changed the fixture; stock and patched SQLite files were byte-for-byte identical (SHA-256 `2b0b90db6ce7b1bd759dc0506b17f46d7dc68bcf7ad7910185bccd9e756ec662`).
- Across 64 warm synthetic reads, Rust allocator calls/requested bytes: fold **128 / 96,256 → 64 / 92,160**; usage **256 / 54,400 → 192 / 50,304**. Both remove one 64-byte temporary per verified read. SQLite-native allocations are outside the counter. This does not remove hashing or journal replay.

Forward/reverse apply checks, stacked apply after the earlier changes and rustfmt passed. No full Cargo workspace or application measurements; no claim about process memory or startup latency.
