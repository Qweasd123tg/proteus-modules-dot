# B59: release compressed page inputs before JSON hydration

Exact Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`. Apply only `candidate.patch` (the small `cache/pages/packs.rs` lifetime change). No active packet directly owned that file. The neighboring B37 page-assembly patch strictly co-applies in both orders with identical tree; see `coapply.log`.

The DEFLATE reader no longer keeps its owned Base64 string or the decoded compressed bytes after their last use. Both are gone when JSON hydration allocates the parsed object. The original adaptive inflater, 256 KiB bound, exact uncompressed byte-count check, JSON read, packed/leaf hashes, typed validation and page/revision logic stay unchanged. Plain pages are unmodified. No new upfront allocation or scratch retained across leaves, no API/storage format change. This shortens lifetimes; it does not eliminate allocation requests, copies or reads.

## Native evidence

Two small binaries linked the exact cached codec and JSON dependencies. The first extracted the exact old/new leaf codec and compared 96 valid payloads (including legacy trailing bytes accepted by the old inflater) and 378 bound, framing, truncation and JSON failure cases. Normal decoded JSON bytes and etags matched. Allocation high-water for single synthetic leaves (raw JSON sizes 8,246 / 32,894 / 131,842 bytes) was:

- 40,886 → 38,639 bytes
- 158,433 → 149,823 bytes
- 620,519 → 554,551 bytes

The second compiled the complete true pages+packs sources and used the real pack writer (inert, in-memory storage RPC fixture). It ran 36 whole, partial, plain-tail and cache-failure reads; requested output bytes and object reads matched. Synthetic whole-section peak Rust allocations:

| Writer-eligible fixture | Before → after, B |
|---|---:|
| Even short rows | 382 120 → 382 120 |
| Alternating large and small | 589 758 → 587 126 |
| Larger varied text | 753 799 → 748 108 |
| Huge leaf plus tiny suffix | 675 268 → 671 754 |

Requests, cumulative requested bytes and final retained typed response sizes did not change in those four fixture runs. No whole-app PSS, latency, live storage/HTTP, full Core suite or Portable run.

Применение: git am 0001-core-drop-packed-page-temporaries-before-json.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: d02621c47896da02cd47e2dce1d4ef3f368cc96b
Дерево: f0647129e8fef2bf568fa98347a512d3eef922e3
