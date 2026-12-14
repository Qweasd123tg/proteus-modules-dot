# 0276-plan-current-progress

[Patch](../../ready/0276-extensions-share-current-plan-progress.patch).

Base Extensions `2664fbd16f94a5598762f21eda6d19690dc65659`. Product +22/−23; tests +8/−1. Popup and badge share the existing selected row's done/total pair, and the old completed-suffix reader folds into the same step iterator. No new cache, no retained step labels. Keep revision/running isolation, hidden completion and two separately tested render orders.

Seven exact hunks. Four narrow native configurations including the existing Dot stack (source includes #0219/#0231/#0247/#0249/#0271) each passed 34 existing tests and four harness tests covering 300 cases. Byte-identical trace. Thirty workload-counter cases did not find additional parses/reads; one popup→badge JSON path parsed once instead of twice. No wall-time/PSS estimate, full SDK host, HTTP or GUI.
