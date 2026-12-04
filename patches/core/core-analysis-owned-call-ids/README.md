# B103 Core: reuse owned call IDs in read-only historical analysis

READY. Core 5c110430ce62b1e57dc700294289ca44b0a2aef9, B103 projected Core
queue df598789e1d061d80d8d7d255030d11fdf35f67f →
9a7d1fa9220e5823dc65ff1879dde4949d2ceea3; strict standalone and both orders.
No shared source or upstream write.

The owned journal entries delivered to the selected-turn UI projection already
have a call ID. Move it into the same (execution ID, call ID) map key; only the
first occurrence needs another ID for the returned step. Move the effect/result
ID out and back across its lookup instead of cloning it just for that lookup.
The original ID, phase folding, journal order, same-ID separation across
different execution IDs (also None), first call shape, and last result/effect
rule remain unchanged. Historical diagnostic response only: no action execution,
permission, admission, journal validation or read path changes.

./run.sh runs the exact extracted before/after analysis projection with
inert journal records and warm Contracts. 3/3 native tests, **288 exact
byte/error pairs** for selected, latest and foreign turn IDs, overlapping call
IDs in different/absent executions, out-of-order phases, effect/result ordering,
unmatched effects, blank/Unicode/long IDs, and failed model records. Also
asserts missing/unadmitted detail errors and that returned result IDs match
their original call. Identical source DTOs; changed warm ToolResult helper
text_or_status is not used. This is not an HTTP or full Core/Portable test.

Synthetic 4,096 call IDs × 173 B, three tool phases plus effect and result
per ID: exact-size Rust allocator requests **20,480 → 4,096**, i.e.
**2,834,432 B** of gross ID copies removed; final ID owners unchanged.
No claim of lower PSS/RSS or faster whole /analysis path.

Применение: git am 0001-core-analysis-owned-call-ids.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 9220059bf87b9bdf5ce2e7f00a5301a3d3aba131
Дерево: 777cd06fc0a75aa65e137aa932ed729236f5a30e
Компонент комплекта: core
