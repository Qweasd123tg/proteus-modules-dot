# W110 — share the model catalog between RAM and its disk snapshot

Core source: `0cfcafd8bf2ea2931446f29bcad49d16da1eb39b`, tree
`0de6d898279f6699b67db599c2fe49f5099446b2`. Duplicate review:
Dot `ab4349aa1abe5905481aacb3b446497cac39573a`, no prior patch in the
exact cache file. The new tree `fde62dd66db2d8db4d6bb3da09ad04fd938c6209`
applies and reverses through a fresh temporary index. One production file:
`crates/proteus-core/src/process_adapters/model/catalog_cache.rs`.

## Before / after

A fetched catalog with an enabled disk snapshot is previously retained in three
separately owned values until disk serialization completes: the original for the caller,
a clone for in-memory caching, and another clone imported into the blocking
writer. Each copy owns the model list, text metadata, and efforts.
The memory cache and disk writer now share an immutable `Arc<ModelCatalog>`.
On reply, the existing owned API receives a clone only if the cache still
owns the original. Cache readers capture the small shared reference under
the mutex and make any owned copy after releasing it.

No public API/wire changes. Scope, key/TTL, refresh single-flight, timestamp
shape, unsupported (`Some(None)`) vs missing/fresh response, stale disk
fallback, disk budget/bytes/write/delete and best-effort join behavior remain
unchanged. Registration, model capabilities, permissions and invocation policy
are not touched.

## Allocation evidence

`measure.rs` uses the exact linked contracts type and serde JSON; fixture data
is synthesized, includes unicode/efforts and is small enough to write as a
snapshot. It measures only the ownership/serialization sequence, not Tokio,
filesystem, wall time or application RAM. Output JSON bytes are identical.
See `measure.log`.

| Write a disk snapshot | Input rows | Alloc/realloc | Requested bytes | Additional live peak bytes (excluding input + expected bytes) |
|---|---:|---:|---:|---:|
| Yes | 10 | 168 → 88 | 16,224 → 12,184 | 12,256 → 4,136 |
| Yes | 1,000 | 16,015 → 8,015 | 1,864,448 → 1,456,488 | 1,340,288 → 524,328 |
| No | 1,000 | 8,001 → 8,002 | 408,000 → 408,040 | 408,000 → 408,040 |

The `Arc` is a single extra 40-byte allocation per present catalog
in this architecture/fixture, including when there is no snapshot path.
This is not claimed as a whole-product PSS/latency or startup improvement.

## Exact native verification

Rust 1.95.0: `cargo +1.95.0 test --frozen -j2 -p proteus-core --lib --no-run --message-format=json`
from the isolated checkout, compiler artifact `fresh=false` and exact
manifest root confirmed. Test ELF SHA-256:
`a6b0c86b0d307f49d75314da725cb124804f85f8b0ca5b1b5e2b630f07e7f071`.

10/10 tests from this ELF: `catalog_cache::` 2 (fresh/negative/stale states,
shares allocation, owned mutation does not touch the cache, previous revision
remains good, exact snapshot bytes and absent/malformed fallback), AppServer
model selection 2, ACP settings 1, HTTP config loading 5 with a local fixture.
Warnings originated in unchanged Core files. Unit tests disable the default
XDG snapshot path; the exact snapshot writer was exercised with separately
created temporary paths. No real model calls, new runtime metrics, public
changes or user data.

[Замер выделений](../diagnostics/wave110-core-catalog-snapshot/measure.rs).
