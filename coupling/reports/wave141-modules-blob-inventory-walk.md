# Session catalog: reuse one path buffer across blob subdirectories

Modules `da2899f32b4f15811c509d261d78d6f4717ea643`, locked Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Dot duplicate check: `b0219cf73592dc5051aad9453a52bb4c826ab4dd`. Original durable.rs SHA-256: `68245e337c9381075702511c060a251342ef17d7221f30b71ceb48787dfbfefd`.

A warm catalog hit still checks the session's blob tree; capture and refresh also share this walker. Previously each directory created a new absolute PathBuf, and even an absent or flat blob root allocated a stack just to pop its first item. Visit the root directly, allocate the pending stack only when a child directory is queued, and reuse the absolute path allocation across directories. The reusable *relative* name passed to the observer and the existing per-entry metadata check are unchanged. Nested directories still have owned queued paths. No new dependency.

This does not skip filesystem observations, loosen integrity checks, change ordering, or reduce file reads. The limit counts observed distinct names, including directories, and cancellation is still checked before each directory and entry. A missing root is still an empty inventory; a queued child that disappears invalidates the scan.

## Evidence

Rust 1.95.0, x86-64 Linux. Direct native tests compiled the pinned walk, FileStamp and inventory helpers and two stock refresh tests, using the Cargo.lock versions of anyhow, serde, ring and tempfile. Both versions **6/6** (2 stock + 4 witnesses). Real native filesystem in disposable temp dirs, no product data.

- The unchanged walk served as the oracle on the same files: 586 comparisons of result, ordered (native relative path, all FileStamp fields), and cancellation-test count. Fixtures: missing/empty root, root is a file, mixed flat and nested tree, non-UTF-8 names, root and child symlinks, depth 16/overflow, every cancellation point plus synthetic callback counts at the inventory limit.
- Additional cases checked five native parent spellings; a child directory removed immediately after it was observed but before traversal correctly failed both scans.
- Counting global allocator, callback only reads each stamp; synthetic walk alone (calls include realloc). Absent root: **5 → 2** calls, 140 → 45 cumulative requested bytes. Empty root: **7 → 4**, 210 → 115. Flat 64 files: **136 → 133**, 1,306 → 1,211. Sharded 64 flat files + 64 child directories + one file each (192 entries): **781 → 651**, 17,882 → 13,815. Byte totals depend on path length and platform; these are not peak or resident bytes.
- Direct and reverse `git apply --check`, exact source hash, and rustfmt check passed. Full Cargo, storage worker, GUI, PSS and wall-time were not measured.
