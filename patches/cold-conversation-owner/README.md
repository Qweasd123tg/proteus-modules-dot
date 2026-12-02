# Core: keep only the requested cold-session conversation

Apply core.patch with git am at Core
ae63596b58bdf19dd676a1d495e933e90d22a9e0.
Verified tree: cedb5d76d531b394e2c4fee22c357b7d73a911b8.

The inactive-session /conversation route and the context map fallback only
consume canonical history. A fresh display cache previously collected a
second full vector of rendered messages for them to discard. The cache now
validates those same typed rows page by page, preserving the existing
source checks before and after the cache read. Missing or corrupt pages
still trigger the same full rebuild. No cached format, HTTP contract,
session ownership, or workspace privileges change.

With real local storage/reference fixture modules, 835 Core tests passed
and 3 were ignored. Tests checked repeat authenticated /conversation
reads without writer acquisition or journal changes, and cache rejection
on missing pages or a mid-read source change. Clean git am verified; also
cleanly applies with #1261 (tree 4f88a12d1caea759d54a5e030c9a16b8272b5d41,
application only). No process-memory or latency benchmark.
