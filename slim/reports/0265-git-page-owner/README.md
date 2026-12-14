# 0265: Keep Git pagination state with its log

Base Extensions `2664fbd16f94a5598762f21eda6d19690dc65659`. [Patch](../../ready/0265-extensions-own-git-pagination-per-view.patch). Production −7 lines; test code +5. Replace the separate cache and pending switches with typed private branch/graph page state. Removes the repeat selection of the same slot after loading it and four `expect` lookups. Foreground refresh clears pending state, while an ordinary refs update invalidates the loaded log without dropping a pending request.

Exact application/reversal on five blobs, 27 hunks. Source and focused native comparisons on upstream and the #0219/#0236/#0247/#0249 stack. Each of four variants passed 68 existing local tests plus four tests covering 42 cases. Traces match for 126 groups of reads, 63 states and 68 widget trees. Exact production modules, locally supplied responses; no remote Git operations, sockets or GPUI.
