# W276 Desktop: a stale bookmark confirmation hands a verdict, not an entire history page, back to the foreground
Upstream Desktop 3ece093f8c7988ba462f676e0d67e3c3802539f2, Dot reference 4cc77aadfb349cc8232197590f9a6fbc06155ef4. Patch SHA-256 86f2d81e16f353cfaab9f1387238748ad222ccccd944835a07135f7d77d74ef6.

For a bookmark outside both resident windows whose stored revision no longer certifies the position, Desktop verifies the user message ID via /history/page. It previously returned the complete typed page from the background worker to the foreground, solely to read one row's role, UUID and revision. Check the exact same values immediately after the read, on the worker, and hand off only the boolean. The late checks on current session key, connection, current revision, viewport, and click generation remain on the UI thread; a stale completion cannot jump a replacement chat. Reading a current bookmark/live row or moving through the timeline normally is unaffected. No new module, API, payload limit, truncation, or altered error reporting.

Isolated native loopback HTTP probe (real synchronous Api::history_page/get_with/read_history_body and typed deserialization; exact background and foreground expressions). All 14 pairs agreed: matching small/single/distributed, wrong/absent UUID, role, revision, both out-of-range directions, empty page, malformed JSON/shape, HTTP error, three queued valid completions. Checked the late UI guard source stayed byte-identical. No full Desktop build or native window test; no real session data.

| Queued result while the foreground waits | Heap exclusively owned by payload before → after |
|---|---:|
| One 12 MiB text row | 12,585,097 → 0 bytes |
| 50 rows × 192 KiB | 9,865,421 → 0 bytes |
| Three 12 MiB completions held before consuming them | 37,755,291 → 0 bytes |
| One small text row | 2,201 → 0 bytes |

The result itself was 96 inline bytes / now 1 byte on this build, not zero-cost task scheduling. Counts are Rust allocator live-byte deltas across consumption *after the network/decode worker ended*, not process PSS, the HTTP decoder peak, or a demonstrated idle/FPS improvement. The three-completion queue is forced in the fixture; the benefit's duration depends on real UI scheduling. At immediate delivery the overlap can be fleeting. The worker still fully decodes the original HTTP type and applies exactly the same validation to malformed/oversized/UTF-8 data.

Reproduce with verify.py and fixture.rs and the two source snapshots; measured results in validation.txt. Strict git apply check clean; unrelated rustfmt change in upstream deliberately omitted.
