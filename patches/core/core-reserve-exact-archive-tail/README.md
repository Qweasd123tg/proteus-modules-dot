# B60: bound the finished history response's row buffer

Exact Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`. One localized candidate in `crates/proteus-core/src/app_server/events/session.rs`; no source edit or publication. Strictly co-applies before and after the current #1507/B36 packet, the identically hashed proposed replacement, and the separately saved original B36. See `coapply.log` for the exact trees.

Archived active history fetch obtains its exact named revision before appending the live portion. `TranscriptParts::append_after` already knows how many rows remain across the skipped completed page and owned progress. When a decoded archive fills its allocation, the ordinary Vec growth used by extending the response may double the entire row buffer to append just one row. Reserve the exact additional rows once before the same clone of completed rows and move of progress. No other consumer can add to this already complete response. A sufficient buffer is unaffected. No new read, request, framing/serialization, lock, session state, skip, error handling or archive validation change. In-memory complete snapshots keep their original full exact-buffer and move paths.

## Native slices, scope and results

The native extract compiled the exact `TranscriptParts` implementation and warmed Cargo-selected Contracts/serde_json. It matched serialized bytes for **1,728** append combinations (including empty/all-skipped, 49/50/51 cutoffs, short and oversized completed tails, absent/present/large progress, nonempty destination and spare capacity), plus **24** complete snapshot combinations. Ownership was also checked: selected live strings retain their original pointers. Fixtures include Unicode, escaped text and structured tool cards.

In the synthetic 50,000-row exact-capacity destination, one pending row yielded capacities **100,000 → 50,001**. The measured row type is 640 bytes, so this avoids reserving **31,999,360 bytes (~30.5 MiB)** of spare row slots. Three pending rows and a mixed completed/live tail give the same pattern. No pending row or already available capacity resulted in no change. Allocation request counts were unchanged in the measured examples; exact reserve can still reallocate the archive and therefore this is not a copying/time saving claim. Reserved capacity/allocator-request bytes are not touched RAM, PSS or RSS. The proof is a 760 KB isolated binary, not an HTTP/SSE/native worker/Portable or entire Core run. No benchmark against an actual user session.

Применение: git am 0001-core-reserve-exact-archive-tail.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: e657c5d76556edfa0b6725539e18a4c5b0379c1e
Дерево: 16adb93684da38e01a47f12fe8dd24c1c9b9f6ef
