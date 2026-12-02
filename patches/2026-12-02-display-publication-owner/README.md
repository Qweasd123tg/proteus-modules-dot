# Core: validate cache publication at the cache boundary

Apply core.patch with git am to Core
ae63596b58bdf19dd676a1d495e933e90d22a9e0.
Tested tree: 79b9482b113ab2dfc6bc6de2e200eb7208150597.

Three publishing paths repeated the same rule: read the saved view, then
accept the view only if both its header and the current journal identify
the source just published. The cache now owns that rule with
load_published_view; callers receive the matching view or None. A different
HEAD is rejected before reading any transcript pages. For a matching HEAD
the final journal identity check is still after page reads, so a mid-read
append invalidates the result. Prepared display still uses its separate
saved-view entry point and can serve an explicitly held older snapshot.
Validation, fallback, cache layout and HTTP contracts are unchanged.

The in-memory storage regression test confirms that a displaced head reads
only the cache header, the matching head returns a view, and a journal append
during page read invalidates the result. Clean git am reproduced the tree.
Applying with #1275 in either order also succeeds (combined tree
d752b733baa0a3f6ba55052fa64c4db49a9d45a7; apply verification only).
No process-memory or latency measurement.

Core library suite with real fixture workers: 835 passed, 3 ignored.
