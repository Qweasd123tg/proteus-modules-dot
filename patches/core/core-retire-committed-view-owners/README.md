# B101 Core: release committed-view inputs at their last use

READY. Base Core `5c110430ce62b1e57dc700294289ca44b0a2aef9`; strict standalone
and both orders on project queue B101 `18a578641509fc99de212325103bcf503c8836c7` →
`e6bc8b22c2b51725759fcc28952f062115165e37`. No source host mutation/publication.

The committed-append display publisher already owns canonical messages, model
context, and appended transcript rows. Once their cache sections and index
records are written, these input owners do not belong to the returned view.
Retire them immediately after their last use instead of retaining them
through header publication and verified tail readback. The generic incremental
fallback retains its inputs because they can still be needed. The committed
path's fallback is separate (reopens from storage), with the same checks,
effects, and error precedence. No change to source identity, canonical
digests, cache contents, storage operations, or tool/policy behavior.

`./run.sh` (warm exact Rust extraction) tested both committed functions with
real cache/page/pack/digest code and contract DTOs. The boundary store,
prefix I/O backing, and renderer are inert fixtures; no live writer, native
storage transport, full Core task, or Portable evidence. **18/18** tests and
**151** A/B outcomes: serialized reply byte parity; ordered reads and
canonical content digests of writes match; prefix/source/revision/count
mismatches, absent/failing renderer, each cache-write refusal, and advanced
readback source remain unchanged. `source-parity.log` verifies shared warm
DTO/hash files against current Core.

At 8,252 canonical messages (~1 KiB text each), 8,192 model observations and
60 display suffix rows, release **11,799,370 B** live incremental Rust
allocations before HEAD publication and the verified tail readback. Incremental
peak of this extracted committed-view stage is **25,527,896 → 19,769,880 B**;
gross allocations are exactly **46,663,814 B** either way. These bounds
include the fixture store's caching behavior and exclude earlier ownership
already present on entry, not whole Core/app RSS, PSS, or latency.

The first measurement's equality assertion detected the inert trace Vec
growing by 24,576 bytes only in the first variant. Both runs now enter with
identical preallocated diagnostic trace backing. No production-patch changes
were made as part of that fixture correction.

Применение: git am 0001-core-retire-committed-view-owners.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: e14442e83fac4701bb487cb7a547a4a5a3154892
Дерево: 177026c0fdceac750a8d04a8bd18644aabb4bc38
Компонент комплекта: core
