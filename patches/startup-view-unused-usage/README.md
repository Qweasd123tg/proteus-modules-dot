# Core: stop carrying usage in the display-only session view

Base Core `1e1c496c7ae067bdcf61ea82ac1e6401d07386eb`.

The internal `SessionReadView` carried a usage snapshot no consumers read. On
large paged startup that forced a full clone solely to keep the original
inside the display-only result. The pending publisher now owns the original
and the display result carries only its summary, revision, rows and cursor.

The usage fields in cache headers and the full read model, publication and
freshness checks, and both usage endpoints are unchanged. This does not
remove the independent clone made by the existing usage endpoint while
publication is pending. No application time or memory measurement.

Apply with `git apply --check core.patch` then `git apply core.patch`.
Verify with `python scripts/test.py -p proteus-core --lib` and the standard
reference and real storage fixture binaries.

818 native Core tests passed (3 ignored), including the paused background
publisher with and without a concurrent append and the latest-usage
projection's tie/unknown handling. Strict forward and reverse apply passed.
