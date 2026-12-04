# B75 Core: borrow usage while publishing the incremental read view

Base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. Existing `Header<U>` supports borrowing a usage report for publication, and full-view/cache paths already use this. Incremental publication had to preserve the original report in case named/HEAD write or read-back failed, so it cloned the entire report into the next header. Move the already decoded header's non-usage sections into a borrowed variant instead. Only header ownership changes: the old usage is discarded sooner after its original validation; the same current report is serialized both times, and still owned by the fallback. No DTO/cache format, revision, validation, journal, permissions, scan, or write/check order changes.

`./run.sh`: 2 focused native tests with exact before/after production incremental method and Header/validation/publish extracts, warmed Contracts, inert storage sections and injected failures. 48 paired visible wire/error, ordered operation, and written-header etag comparisons across valid incremental publication, strict/append errors, malformed report identity, suffix mismatch, early cache failures, named/HEAD write, read-back and full-fallback branches. Nine allocator pairs: 4, 256 and 4,096 usage rows, each with success, named write rejection and read-back rejection. Provider token counts and null usage, UTF-8 model names, and previous tool inventory included. No live storage worker, full Core suite, HTTP route, GUI or Portable run.

4,096-row synthetic report: 9,559 fewer allocator requests and 887,844 fewer requested bytes in every tested publication/fallback branch. In successful local projection, extra live peak 10,515,579→9,627,735 B; named-write rejection 9,731,857→9,626,617 B; read-back rejection peak unchanged (17,685,237 B). Retained live bytes match; these are Rust allocations measured relative to pre-built input, not application PSS/RSS or latency.

`./coapply.sh`: strict standalone and B38+B58 both orders, plus private b75start projected queue. See coapply.log. No publish from this lane.

Применение: git am 0001-borrow-incremental-usage.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: cccaf8adb7e3f342698e60671ed4a5c9edfa7569
Дерево: d659df37455b374c6021326b0dc341d1ed9529ab
