# Portable build-cost report: reuse the ordinary binary size

`0099-desktop-reuse-portable-report-artifact-size.patch` SHA-256
`dabcdf6ae3ef470970b3b76627282857a3bf496a82e14a5ebfcf046da901a22e`.
Shared Desktop base `0703664afffa280f5d0390a1544721b19db8bb39` →
`ecf211c5971849b4993759f5898306b5fd96a9d1`; applied and reversed in
the full Git index. The earlier shared tree `2b2411192b36b5d07f2cadb8571268b3ca26a217`
also applied/reversed (`f0a1256cb66fe346b818e5e1decdf051646f8da4`).

The post-build measurement reads the published Portable under the update
lock. Its payload walk already obtains the size of every regular file
without resolving links. The subsequent `bin` listing now reuses that
size for direct regular files instead of calling `is_file()` and
`stat()` on each again. It still iterates `bin` in the same order and
uses the previous follow-link path for aliases and linked `bin`
directories. This changes only the derived report, not build stages,
artifact validation, checksums, publication, or file resolution outside
the report. Added 12/removed 3 lines in the report and strengthened one focused test.

14/14 build-cost tests before/after each on CPython 3.12.16 and 3.13.5.
On a local fixture with 32 real regular programs, direct binary
`Path.stat` calls fell 96→32 on both versions. All measured file stat
calls fell 114→50 on 3.12, 113→49 on 3.13. Report JSON bytes/order matched.
Zero-size files, normal/dangling aliases, nested files, hardlinks, FIFO,
a linked `bin` and missing `bin` also matched. This measures report file
probes only, not Cargo speed or application runtime.

Logs: `report-stat-apply.log`, `report-stat-ordinary.log`.
