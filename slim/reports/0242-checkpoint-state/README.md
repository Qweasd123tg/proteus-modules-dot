# 0242: One checkpoint state owner

Base Core `22e7ed2aa9a8775655bc2b5c6651d83357f3e096`. [Patch](../../ready/0242-core-own-checkpoint-capture-and-cursor-together.patch).

All accesses to the cumulative compaction report cursor already held the history capture mutex. Put the cursor and capture in one private state under one lock. Adds six production lines net, removes one Tokio mutex and one nested acquisition. Keeps the separate atomic count used for preparation validation. No change to the writer, lease, journal data, or cancellation rules; this is not a claim of identical timer scheduling.

The two resulting Git blobs are exactly `a58e09dee3ed8ff7a47597593d40b6b4b4e3ae8b` and `5ea6b2d7b49e264ace4daea550e4cb87f5272722`. Tested with Rust 1.100.1 using the complete before/after checkpoint.rs and real HistoryCapture with a Tokio mutex, and a local fixture constructor matching the runtime constructor. Three repeats per side, 108 equal traces per repeat (14,134 bytes). Covered cumulative reports, cancellation, recovery, competing calls, tool results and mocked store failures. Before a writer hand-off, dropped work did not admit a write; after the fixture hand-off, retry waited and did not repeat the write. The writer, model context, and store were fixture implementations; the remainder of the production turn and real disk recovery were not built or run.

For integration on a full Core checkout, use the existing runtime tool-admission and module-swap checkpoint tests and include the matched Modules worker when testing persistent history.
