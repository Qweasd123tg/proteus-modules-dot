# 0273: One Storage blob-read implementation

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0273-storage-share-exact-and-bounded-blob-read.patch). Production +42/−49 (−7). The exact-reference and hash-only routes share the read, hash and reply code. A private enum preserves each route's existing size semantics and errors. Locator ownership, path resolution, lock placement, length short-circuit and SHA verification are unchanged.

Three exact hunks and reversible source. Native focused Rust comparison with real file reads, hashes and Base64 plus a local fixture behind locator/control: 19,397 pairs, 314 successes and 19,083 refusals. Includes tampered data, invalid locator and maximum length, failed exact length before SHA, and post-hash mismatches. Complete worker, live API and durable history were not tested.
