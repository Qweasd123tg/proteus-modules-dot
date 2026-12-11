# W223 Modules: one update rule for session catalog blob stamps

Baseline Modules `da7b5949fea15e1ce89d961e13f71bfa892040e7`. Patch SHA-256: `e966f5c14ffb68ecc184026dfe143dd7b6029132afadf9d9f84412a1b23fe970`.

Three copies of the same changed-file rule existed across the catalog refresh and incremental writer: replace a known file stamp without allocating a new key, otherwise add an owned path. Now one private primitive performs the update and reports whether it inserted a distinct key. The refresh counts only new unexpected keys; the writer still re-reads and verifies every file/ancestor before publishing observations. Initial full inventory collection is deliberately untouched (it can insert directly). No changes to stamp format, filesystem access, caps, cancellation, or handling of deletes/failed scans.

**Evidence:** clean forward/reverse patch checks; Rust 1.95.0, offline. Native test harness loads the production catalog map type and FileStamp, real filesystem stamp reader, inventory traversal/matching/refresh/update/digest functions, and the original two refresh tests directly from pinned Modules source. This private path does not depend on Core DTOs or protocol types. 4/4 native tests per arm. Exhaustive 7,776 ordered five-observation sequences (38,880 steps per arm): after each step counts match a reference map; final inventory and change/no-change result match the reference; differential digest `12de9f8ee8e3916eca3f5767a275deeef8f8568f11d15fea4cdd50b25f5997da` is identical. Real temp-filesystem checks cover nested files/directories, repeated names, same-key allocation retention, missing files, wrong types, symlink rejection, and the 16,384-entry cap.

No whole storage build, SQLite/HTTP/GUI run or performance claim; no upstream writes.
