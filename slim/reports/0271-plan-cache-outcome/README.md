# 0271-plan-cache-outcome

[Patch](../../ready/0271-extensions-store-plan-lookup-result-directly.patch).

Base Extensions `2664fbd16f94a5598762f21eda6d19690dc65659`. Product −14 lines. Store the ready/empty/error result directly instead of a private enum plus conversion. A pending 409 still uses a borrowed message and retries still clear errors only. Keep the two root owners separate because their keys and lifetimes differ.

Nine exact hunks. Separate SDK and Plan bin/test metadata and a small native stand containing the actual cache, model and presentation with local replies: 14 existing tests and 343 transition cases on four variants. Identical 46,376-byte trace. Source compatibility with #0219/#0231/#0247/#0249 checked; #0231's main.rs behavior was not exercised by the stand. No live HTTP, executable stdio, or GPUI run.
