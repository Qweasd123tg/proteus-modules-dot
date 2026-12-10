# Core: index line counts only for files on a truncated commit card

Base: Proteus-harness/Proteus-core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Checked against Dot `architecture/reduce-coupling@52a8160deb7c72116ff255309f9ffd3a63f2c377`; the existing workspace-status filter is reused, not duplicated. Applies standalone and after #0617.

The commit detail card returns at most 1,000 file rows. Before this patch it retained the numstat hash table for *every* path Git reported, even when the visible list was truncated. Capture the same two Git outputs in the same order, build the same bounded list and, when truncated, index only its paths. Counts are still resolved from the complete captured byte stream (a later entry may replace an earlier count, or mark it binary). Ordinary complete cards do not build the membership set. The tradeoff is a second pass over visible rows to attach their counts; on truncated cards the temporary membership set also contains up to 1,000 paths. File/path output ordering, counts, binary/unknown values, error behavior, output/admission budgets and permission checks are unchanged. No new Git command or cache.

## Evidence

Rust 1.95.0, isolated native projection with the exact Core `files`, row serializer, numstat parser and Git read launcher; real git on a temporary local commit and separately injected byte/error fixtures. **2/2 standalone; 2/2 with #0617 underneath.**

- Local commit with 1,013 new files, one line each: exact same JSON for the first 1,000 in order, all marked added with correct line counts and the truncation flag. The count table went from 1,013 to 1,000 paths.
- 112 fixture comparisons per run: empty to 24,000 paths; exactly 1,000 visible rows and overflow; partial name output, incomplete final records; renamed and copied paths, non-UTF-8 names, binary/duplicate numstat entries, missing counts and both read failure positions. Exact serialized bytes/errors and Git argument order compared. Rustfmt, diff check and clean application checked.
- 24,000 path fixture, each Git output inside the original 512 KiB limit: **24,000 → 1,000** retained count-table keys. Peak additional live allocator-requested bytes during the projection **2,818,587 → 977,658** (includes the fixture's owned read buffers; excludes fixture preparation and final JSON encoding). Not RSS, GUI memory or a timing claim. Git still emits the same bytes. No full Core/HTTP/Desktop run.

Replay: `python3 verify-card.py <Core-clone> ready.patch <matching-Cargo-build-JSONL> <rustc> [0617.patch]` (matching dependencies already built). The standalone witness compares stock/patched, or #0617/#0617+patched, then cleans its temporary files. 

Patch SHA-256: `e8470f3c14c2a67d9f31f55dafb8a68a63d0ded414a55236157f416118cbc6bc`. Witness SHA-256: `e5a6fcdbd3155ed5a6b6db22f1e932601da1a1e51641aefd4e13fa9a100949a7`.
