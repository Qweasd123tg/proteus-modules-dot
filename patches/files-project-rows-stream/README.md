# Build Files widget rows directly during traversal

Upstream: `Proteus-harness/Proteus-desktop-extensions`, base `c0c9bfae5991936dbab765b518285859a363159b`.

**Remove:** The intermediate vector of every `Line` and its separate map into widget rows. The project traversal emits each line to the existing presenter, which materializes only the final row vector. Preview uses that same presentation without acquiring network dependencies.

**Keep:** Project owns the listing loader boundary, cache, folder folding, limits, order and pruning; the presenter owns labels, icons, menus and selection. Post-traversal selection checks remain, including inconsistent listings supplied by another host. The tree widget schema and directory request sequence are unchanged. This removes staged row storage, not a claim about whole-process PSS or latency.

**Verify:** 47 native tests passed (`cargo test --locked -p extension-files`). 22 standard wire frames matched byte-for-byte. The targeted old/new runs matched one deep expand frame and the same two cold reads, plus three selection frames covering normal and inconsistent listings. Both patch directions checked. To repeat targeted runs, call each Python fixture with `EXTENSIONS BEFORE/files AFTER/files`, pointing to staged packages.
