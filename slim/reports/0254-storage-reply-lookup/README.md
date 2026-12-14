# 0254: Use one nested lookup in Storage replies

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0254-storage-share-nested-reply-slot-lookup.patch). Production +4/−10 (−6). Use the existing `slot_at` for session keys, document values, acknowledgement records, and generic row arrays. No reply shape, ordering, or error string change.

Exact four-hunk round-trip, Git blob `676871e6` → `2d3f9075`. The old and new Rust expressions produced identical bytes, errors and callback order in 4,992 comparisons (2,496 per serde_json map mode). The fixture used synthetic Value envelopes and a marker for ACK hydration; it did not run the worker, DTO encoding, or disk path. Rust 1.95.0.
