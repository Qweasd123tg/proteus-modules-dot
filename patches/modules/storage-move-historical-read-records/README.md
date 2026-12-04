# Move decoded messages in historical conversation reads

The read for an old history revision or the state before a compaction already owned its decoded journal records. It borrowed those records again solely to populate the temporary validated fold, copying every appended/replacement message even if the requested revision had already been selected. Reuse the existing move-aware fold used for reads of the current conversation. The selected snapshot still owns its returned messages. The complete pinned prefix is still verified, reset invalidation and before-compaction selection stay in their original order, and the resident writer and stored data are untouched. No skip, cache, new API, or new permanent test.

Native exact-lock session-storage crate bridge: 128 product tests + 1 private differential fixture passed; 1 pre-existing ignored. Both SQLite and JSONL exercised. The unchanged suite includes recovery of a conversation before compaction, invalidation after an intentional reset and preservation of the selected model context with trailing records. Full workspace, HTTP, Portable, latency and PSS not measured.

Fixture: eight 32 KiB append payloads, reading revisions 0, 1, 4, 8 and invalid 9 on both backends. All 10 serialized conversations/error messages matched the baseline SHA-256, and returned messages were checked against the expected prefix. For revision 4 the 132,187-byte response was unchanged. Thread-local Rust allocator calls during the service request, excluding output encoding: JSONL fresh allocation bytes 742,737 → 478,825 (343 → 327 calls; resize totals 65,202 → 65,714 B); SQLite 691,448 → 424,672 (96 → 78 calls; resize totals unchanged at 1,024 B). These are cumulative requests of the Rust allocator on this fixture, not peak RSS, disk bytes, or direct SQLite C allocator counts.

The change applies cleanly both before and after the current neighboring snapshot changes (#1473 and #1479), producing an identical tree.

Применение: `git am 0001-storage-move-historical-read-records.patch`
База: `f7e3f0b3b656a3a70816d06605504eb021b2f8bd`
Коммит: `2774a11026471b4e3495f80750a2ee966b263da1`
Дерево: `6cbbe5b40802ac4ebd96ca7c14bf5a59e2219ceb`
