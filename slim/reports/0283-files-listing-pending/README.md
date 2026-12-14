# 0283: Let Files listing report whether the read is still pending

Base Extensions `2664fbd16f94a5598762f21eda6d19690dc65659`, **apply after #0226**. [Patch](../../ready/0283-extensions-return-files-listing-pending-once.patch). Product +46/−53 (−7). Folder loading reports pending along with the visible listing. Remove the separate subtree-loading adapter and follow-up state lookup, while still showing a stale listing on pending, handling failures, and respecting collapse, retry and traversal limits.

Exact tree.rs preimage `2d533084` after #0226, result `d68ff2e0`; verified reversal. Focused native before/after both passed 39 existing plus three targeted tests, with 1,994 scenarios and 5,670,541 identical trace bytes. Real crate metadata also checked on the additional SDK/files stack; this report does not claim that full stacked runtime or live HTTP/GPUI ran.
