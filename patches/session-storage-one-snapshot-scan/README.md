# Session Storage: one validated snapshot scan
Modules base: `b0c70affb93bcb8cce5bfdf27e4c8a3d1f70dc88`. Expected clean applied tree: `130ecb0e3caa26b8471ceb9b9eb915b3ec5ccfde`.

Current, usage and historical reads go through the same pinned scan. The historical callback still takes a boundary before compaction or immediately at the selected revision, drops selections on deliberate reset, and never returns before the full snapshot is checked. In particular, current history can share a history revision with a prior point while later model records advance session_seq; the two responses are not interchangeable. No IPC, on-disk format or permissions change; this is not the chat-fork feature.

Verification: 127 tests passed across the storage library and worker (one ignored). The new boundary test runs against JSONL and SQLite. Two actual worker builds returned identical serialized response hashes for an early revision, final revision and current state of both synthetic JSONL fixtures (5,000 and 50,000 messages); journal hashes stayed unchanged. No speedup is claimed.

Apply from a clean checkout of the Modules base with `git am modules.patch`.
