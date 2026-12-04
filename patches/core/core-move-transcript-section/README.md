# B89: transfer the prepared transcript section into an append

**Ready**, scoped to one private Core cache index. Base Core `5f47abc619b0086c0a09ab52d82eb2e65f59977a`; exact queue index `b89start-core.index`.

When committed or incremental display publication decodes the prior cache header, that header already owns both the page and packed-object lists. It modifies a local header to publish the next revision. `append_section` used to clone the entire transcript index even for zero added rows. The new caller moves this field directly and assigns the returned owned section. Existing validation, partial-tail retrieval/hash/type/count checks, byte budgets, pack selection, content addresses, writes, and subsequent header publication/readback are unchanged. A failed append drops the local unpublished owner and takes the same caller fallback; the old immutable named revision remains a separate storage object. No change to access, journal or public schemas.

The conversation index remains unchanged on purpose: moving it as well conflicted with strict both-order context in the queued B75 packet. Do not widen this patch without coordinating that owner.

## Narrow proof

- `./run.sh` extracts the exact baseline/candidate Core `pages.rs`, real `packs.rs`, JSON size limit counter, etag/content-hash code, and committed section assignment lines, and compiles a Rust pair using warm dependencies. The cache transport is an inert in-memory fixture with ordered I/O recording and write failures; real hash/deflate/serde code is executed. This is not a full Core compilation, worker/HTTP run, portable run, or application-wide RAM/latency result.
- 8 tests pass: **88 successful paired updates** (0 through 1050 prefix rows; empty, partial, full and packed leaves; 0 through 401 added rows) reproduce exactly the same section manifests, physical cache values, ordered storage operations, bounded read results, and prior named section reads from the updated fixture. **14 paired failures** cover malformed header leaf count/size/hash, invalid pack span, insufficient known history, missing/corrupt tails, matching-hash malformed typed/count tails, and each failed storage write attempt; same returned failure and partial write order.
- Existing pack tests run twice and the exact JSON-size tests once. The production pack test is adapted to explicitly retain its old section where it needs to test pinned reads; this test-only copy is not present in either publication path.
- 16 interleaved paired trials of 50,003 decoded rows (1,001 logical pages and 125 packed spans), measured around only the unchanged conversation update + changed transcript update:

| Added rows | Allocator requests | Gross requested bytes | Incremental peak bytes | Median (µs) |
|--:|--:|--:|--:|--:|
| 0 | 2130 → 1002 | 221208 → 104104 | 117104 → 104104 | 748.49 → 667.34 |
| 1 | 2168 → 1040 | 225903 → 108799 | 120759 → 105672 | 906.61 → 815.45 |

The robust result is 1,128 fewer allocations and 117,104 fewer requested bytes in both cases. Timing ranges overlap; no latency claim. Stage peak differs because the conversation index copy still occurs independently.

- `./coapply.sh`: standalone, strict both orders with B37/B75/B76 (byte-identical Git trees), complete queue applies `600d960045d0` → `96b34acdfffa`. It uses the designated disposable object dir and private index, without source edits.

Применение: git am 0001-core-move-transcript-section.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 07ccdf08b7566777425e50f8da5fca292a962ded
Дерево: 8ea54c797eedb77cb89142efe2285960e1eaa712
Компонент комплекта: core
