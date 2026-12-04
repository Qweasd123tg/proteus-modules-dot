Core: resident GET /history now encodes the captured completed and in-progress rows directly, without cloning the transcript into a second array. Public owned Rust API, cold/archived history, storage checks, JSON order and error statuses are unchanged.

Scoped native verification: 3 tests, 423 exact successful/error HTTP response and trace pairs, 400 owned API checks, independent view replacement and poisoned-lock coverage (real Serde/Tokio/Hyper; storage/lookup stubs). Synthetic 512 resident rows: 4,462 → 17 allocation requests, 4.37 → 2.21 MB incremental allocation peak with shared view; replaced view peak unchanged. No full application/Portable measurement. Strict apply on fresh Core 5c110430 and both orders with the active queue.

Применение: git am 0001-core-serialize-resident-history-directly.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 953e7437a3cb17f0ef687e8ba9dc8faed7588437
Дерево: fbdde612b9bc9d7b684bd6b26e5d7ae3eee02943
Компонент комплекта: core
