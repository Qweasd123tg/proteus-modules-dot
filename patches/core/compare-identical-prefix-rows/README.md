# B78 Core: avoid rehashing semantically proven identical cache prefix rows

Base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. When a partial saved transcript leaf is extended, the old/new page hashes differ even though many individual rows are identical. Previously every compared old/new row then went back through canonical JSON serialization and SHA-256. After the same validated page read and current-row serialization, a strict structural match now proves only identical canonical JSON representations (same container shapes and key order, exact scalar values and integer Number equality). Floats are deliberately not certified, including equal or opposite signed floating zero; unusual or unequal shapes go through the original two etags. Leaf/pack/content hashing, requested row handling, canonical hash fallback, sequence/layout, revision/gates and wire/cache format are unchanged. Persisted etags are not changed.

Run `./run.sh` for exact before/after prefix functions, actual cache page writer/reader/codecs and the real Contracts etag on an inert storage boundary. Direct comparators assert no false-positive against real digests, and runtime cases check the same result and exact read order with partial/complete appended leaves, early/late edits, missing projection rows, malformed cache, missing page, corrupted hash and both signs of float zero. Timing is the whole local prefix probe over pre-built pages, including page read/decode/check and row projection, with warmed dependencies, not a release runtime, real storage or whole-app benchmark.

Run `./coapply.sh` for strict standalone, B37+B38+B58+B75+B76 in both orders and B78 projected queue. This lane did not publish.

Results: 9 focused tests pass, 126 edit/append/identical/missing-row response and read-trace pairs, plus four signed-zero comparisons and three invalid/missing leaf cases. All 361 direct JSON pairs used canonical hash as the positive-proof oracle. On 47 unchanged rows in one modified leaf, canonical etags 95→1 (the leaf hash remains), 94 fewer Rust allocations and 6,016 fewer cumulative requested bytes, same reported local peak for normal input. Across 25 interleaved pairs, local median 3.856→1.486 ms for short rows, 272.7→92.5 ms for synthetic 64 KiB rows, and 22.79→22.56 ms for a first-row mismatch (overlapping quartiles); no real storage I/O latency or application PSS claim.

Применение: git am 0001-compare-identical-prefix-rows.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: ba967289990c50051af59c19a9649f6fdf811c7a
Дерево: a68c76c373358a9d4d1c1eaaf5f947f02eee9daf
