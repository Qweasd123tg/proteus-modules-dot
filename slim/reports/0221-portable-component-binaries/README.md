# 0221 — Portable binary ownership in one place

Desktop `784ffa11ba26cd473255d6d8e60df826ae03de1f`. The same helper specifies Core's two shipped binaries for debugging-symbol separation and copy-stage replacement. The first operation considers all selected installers; the second still considers only the leading binary installers. Legacy ready bases without TUI are unchanged. Build script +10/−11, no product code.

On both sides: 53 portable compatibility tests and 390 structural cases (65 installer orders × 6 configurations), identical 55,247 bytes. Applied and reversed on 15 exact source blobs; no Rust build or full portable package. Reproduction fixture and source manifest alongside this note.
