# Recover the end of an interrupted JSONL append with a faster reverse LF search

Modules `da2899f32b4f15811c509d261d78d6f4717ea643`, lockfile Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`, Dot `d76aa77643061e5e994885f028eaa597348bdf23`. This is physical complete-frame discovery, not #0513's display-tail projection.

A complete journal still checks only its last byte. A torn append needs to find the preceding newline; keep the existing reverse 8 KiB file reads and replace just the per-byte reverse search inside each block with memchr::memrchr. The jsonl-frame-io feature already includes memchr, so neither the manifest nor the lockfile changes. Same result and file position; the discovery function does not truncate or repair the file. No change in allocations, bytes read, journal integrity checks or write durability is claimed.

**Linux, native x86-64, real temporary files, warm OS cache.** Each number is the median per call over 31 paired batches of repeated actual complete_jsonl_offset calls. The arms alternate order, operate on the same already-synced file and require the known correct offset every time. Caller and memchr both built at Rust 1.95.0 opt-level=3. This is the offset-discovery phase, not product startup or fsync.

| Incomplete suffix after a complete row | Before | After |
|---|---:|---:|
| None (normal file) | 398 ns | 404 ns |
| 7 bytes | 678 ns | 673 ns |
| 4 KiB | 2.47 μs | 0.83 μs |
| 64 KiB | 30.86 μs | 4.39 μs |
| 1 MiB | 0.495 ms | 0.071 ms |
| 8 MiB | 4.33 ms | 0.75 ms |

Separate 17-batch control with 1 MiB of complete JSON rows before the suffix: complete file 407→401 ns; 7-byte tear 941→913 ns; 8 KiB tear 4.49→1.00 μs. No meaningful win for normal opens. With both components unoptimized, long tails still improved (~5.79→2.02 ms at 1 MiB); very short tails could be slower (~0.1–0.3 μs in one control). A deliberately mixed instrument setup (optimized scanner, old unoptimized memchr rlib) instead regressed at 1 MiB, 0.50→2.02 ms; not evidence for a release build. The eligible benchmark therefore rebuilt memchr at the same optimization level as its caller; all crate src/ files matched the pinned Cargo archive/hash, with the same alloc/default/std features. Timings are machine- and cache-dependent; recovery frequency on user sessions was not measured.

Compiled the full record-store library directly with jsonl-frame-io on both arms. Native isolated real-file tests 3/3 with both matched profiles, including 968 exact offset & cursor comparisons, empty files, LF positions around block boundaries, tails with no complete row, read-only pinning versus explicit writer truncation, missing input, and a write-only handle returning the same error. The two paired benchmark/control tests also passed. Rustfmt + forward/reverse git apply checks passed; no full Cargo, application worker, portable or Desktop run.
