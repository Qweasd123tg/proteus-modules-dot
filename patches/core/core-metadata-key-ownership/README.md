# B102 Core: move the existing metadata key into the blocking read

READY. Core `5c110430ce62b1e57dc700294289ca44b0a2aef9`; strict standalone,
B102 queue `e6bc8b22c2b51725759fcc28952f062115165e37` →
`df598789e1d061d80d8d7d255030d11fdf35f67f`, both orders.
No source host or upstream mutation.

The existing asynchronous metadata read owns the key before handing it to the
blocking worker. Its synchronous forwarder borrowed that key and allocated a
second one for the same storage request. Move the original key into the request
inside the existing worker, and remove the now-unused forwarder. The only
other caller was a runtime integration test that is already async; it now
calls the production async path including the worker and joins it. Public
API/IPC shape, request error and missing-result handling, exactly one
ReadMetadata with the same session locator, leases and storage lifecycle
are unchanged. No policy or tool path is changed.

`./run.sh` uses exact extracted before/after methods, real Tokio runtimes,
and actual storage Contracts with an inert trait backend. All 3 tests pass.
100 paired outcomes use real single- and multi-thread runtimes, with worker
thread identity asserted (not the task's thread). Compare exact request bytes,
missing/found documents, wrong response, typed storage failure, invalid keys,
and deliberate panic/JoinError classification. After the worker enters, abort
the waiting task and verify the worker finishes exactly one identical request
in both variants. Printed panic messages are intentional. The changed existing
full runtime integration test was not run as part of this extract.

For 1,024 legal 223-byte keys, 223-byte allocator requests are **2,048 → 1,024**,
removing 228,352 copied key bytes in aggregate. This is one tiny per-call copy
and one internal forwarding method removed, not a measured UI/peak-memory or
latency improvement. Core production code shrinks by 4 lines; test gains 1.

Применение: git am 0001-core-metadata-key-ownership.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: 2c866189fad6cc6107e29d211ea751bc283062fb
Дерево: 4e344695b50e60af4a778ff7a81ca0def296a3a2
Компонент комплекта: core
