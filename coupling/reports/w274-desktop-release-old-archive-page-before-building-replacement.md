# W274 Desktop: discard a superseded archive window before projecting the replacement
Base 3ece093f8c7988ba462f676e0d67e3c3802539f2, Dot reference 249725e2b6600d8d08545783f5ec6d55c1381d0c. Source patch SHA-256: 070b0e571fd430a28e80a30d76c0ce9ea27f5e50c5d4652ce6cadc48c0f4e883.

**User path:** drag the scrollbar to a second archived position in a long saved conversation. The accepted page is decoded and projected to a new Transcript. The replaced archive used to remain owned until after full projection, just so window_changes could compare old and new row keys. No overlap is possible: empty_window shares the live monotonic allocator, reset has no old rows to reuse, and new rows obtain fresh keys even if the same server message IDs are present. Remember only the old display count, retire the archive, and emit the same full replacement splice after projecting the new rows. Existing revision/range/target rejection paths return before releasing the reading window. The current live tail is never discarded.

**Results:** isolated optimized native Rust, exact History::accept_seek, Transcript::empty_window/reset/Entry::from_wire and former window_changes implementations, real AppTranscriptPage etc. The transport is a typed fixture, not HTTP, and no full GUI build. A repeated seek into the same messages after a stale reply preserves the former row on rejection, then returns the expected full edit with fresh keys. Both versions also produced exactly the same 2,048 programmatic seek traces (1,363 accepted, 685 rejected; output hash of displayed keys and byte content 16701982228377555669, same live state and final allocated key); plus eight paired synthetic memory scenarios/runs covering first seek, scalar, distributed, dense, externally pinned and stale data.

| Typed payload + previous archive | Extra requested Rust heap above entry while accepting, before → after |
|---|---:|
| 1 × 12 MiB text in each; old payload exclusively held (3 pairs) | 12,583,032 B → 0 B |
| 50 × 192 KiB text in each | 202,412 B → 0 B |
| First seek, no old archive, 12 MiB | 12,583,032 B → 12,583,032 B |
| Previous 12 MiB row still held independently via Arc | 12,583,032 B → 12,582,928 B |
| Stale revision | 0 B → 0 B |

The synthetic dense case had ~24 MiB already live (old and wire text) on entry; total requested heap high-water **37,756,517 → 25,173,485 bytes**. The isolated process also showed about 12 MiB less PSS just before the largest wire String was freed in this case. Those are not whole-app RAM, a continuous PSS maximum, cold-start numbers, or a prediction that every jump saves 12 MiB. The independent owner control reproduces why UI-held rows can erase most of the savings. Adjacent paging, soft cache limits, malformed-page decisions, scrolling geometry, and timing untouched. No unsafe source code added.

Reproducers: verify.py compiles exact source excerpts and real pinned protocol artifacts with Rust 1.95; fixture.rs drives cases and measures allocation, validation.txt has before/after outputs. Native regression in ready.patch. Strict git apply --check and rustfmt check passed.
