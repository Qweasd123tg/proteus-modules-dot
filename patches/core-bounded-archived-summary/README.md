# Core: summarize paged history without retaining the archive

Base: Proteus-core `58ccd1f3a261ae2a01167a0a4b6d0ac8cf2052a9`.
Apply with `git am /path/to/core.patch`.

The fallback catalog summary for a live session can have a pinned archive.
Where it only needs a count and an excerpt, visit and validate the archive
pages instead of collecting all display rows. A startup projection still
being written can supply the same fields directly from its already validated
rows. Preserve the first usable user excerpt, otherwise the first usable
text, and the existing overlap with live progress.

The typed page decoder, all checksums, source revision, and missing/corrupt
cache recovery are unchanged. Full-history and page requests keep their
existing output. This is not a cold-start, general catalog speed, or total
application memory measurement.

A native Core test with the real synthetic JSONL storage fixture and 2,048
rows of about 4 KiB compared the exact same named, populated cache. Four
paired reads, alternating order, produced the same count and excerpt.
Core heap above the pre-call live allocation baseline peaked at
10,080,840 bytes for the full-read path and 579,913 bytes for the summary.
That excludes worker heap, PSS and any cache rebuild. Allocation counts
are tracked in the test binary, not inferred from row count.

Optional reproduction in a disposable checkout after applying the patch:

```sh
cat /path/to/alloc-probe.rs >> crates/proteus-core/src/app_server/read_model/tests.rs
RUST_TEST_THREADS=1 python3 scripts/test.py -p proteus-core --lib measure_archive_summary_heap_probe -- --nocapture
```

The standalone allocator probe is not included in the upstream patch.

Checks: 788 Core library tests passed (4 ignored), and 34 Session Semantics
tests passed. Named revision, incomplete publication, corrupt final page,
all four disposable-cache fault modes, and Unicode excerpt priority are
covered. Clean apply reproduces tree `acb7376deb54c54894b83e624bc95de9ba7a6bf6`.
#1312 passes apply-check on top. No Portable build.
