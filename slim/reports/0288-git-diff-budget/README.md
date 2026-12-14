# 0288: Derive Git diff page budget from the retained prefix

Base Extensions `2664fbd16f94a5598762f21eda6d19690dc65659`. [Patch](../../ready/0288-extensions-derive-git-page-budget-from-prefix.patch). Product −5; tests +3. Keep remaining bytes on the last retained file part instead of a separate page total. Truncating on a changed revision restores the budget without re-summing; empty and explicit refresh return to the original limits. Preserve file count, byte bounds including metadata, deferred requests and paging order.

Ten exact hunks. Four narrow native variants (including #0219/#0236/#0247/#0249/#0265) each passed nine existing and two targeted tests. Equal 300 scenarios/924 states including failures, revision changes, navigation and budget boundaries. Large patch bodies compared via sizes/state/headers, not full 4 MiB wire hashes; no network, GPUI or timing claim.
