# Files: forget the old document mode after a workspace item is deleted

**Base:** Proteus-desktop-extensions `ae71d632df28529516de7e886ac72f80bac494a1`; Dot checked through `7496715b25a51a12ba81f6561905ccff79519680`. One production line. The existing Files code resets selected/expanded state after a successful delete response but keeps the corresponding file/diff mode indefinitely. If another file appears later at the same path, a document opened directly can start in the **old diff** instead of showing the replacement's contents.

Remove stored modes only for the acknowledged path and its descendants, reusing the existing component-aware path predicate. A sibling sharing a name prefix (e.g. `docs2` when deleting `docs`) stays intact. Pending or rejected operations, ordinary view close, explicit mode choices, rename, storage and protocol are unchanged. No workspace-delete implementation or permissions changed.

**Checks**

- Rust 1.95.0, stock Files **59/59** before and after; production binaries built with warnings denied. Both test compilations have the same pre-existing pointer-temporary lint in an unchanged tree test. The stock protocol-4 Files loopback exercise passed on both binaries (**40 messages** each).
- Eight targeted real protocol-4/stdio process runs with an in-memory HTTP fixture (no real filesystem operation): before/after × single file/folder × HTTP 200/409, with the response deliberately held first. While pending, both show the old diff. After 200, reopening the same path with fresh fixture content: baseline displayed its diff; patched displayed the file text. After 409 both retained the old diff, and the similarly named neighboring path kept its own diff in every run.
- Larger synthetic cleanup: modes for 4,096 deleted paths plus one neighbor, set through the Files action handler. After an acknowledged mock deletion, baseline retained **4,097 records (80,826 key+mode UTF-8 bytes)**; patched retained **1 record (16 bytes)**. These are logical contents, not allocator capacity or whole-app PSS.
- Forward and reverse apply checks pass. No GUI, real filesystem deletion, Portable build, or upstream writes.
