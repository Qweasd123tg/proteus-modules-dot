# Reserve the exact compact startup-history digest count

Core base `5c110430ce62b1e57dc700294289ca44b0a2aef9`. Certified compact startup rows produce one 32-byte digest each. Reserve that count once rather than geometrically growing a fallible collection. Keep the existing typed canonical digest, ordering, and fallback on allocation refusal. The full history path is unchanged. No effect on persistence/IPC format or history acceptance.

18 targeted native tests passed, including 4,410 canonical byte/digest cases, exact counts through 65,536 rows and forced reservation refusal. For 50k rows: 15→1 allocator requests to build the digest vector; total allocations for it 4,194,176→1,600,000 B and logical live peak 2,097,152→1,600,000 B. Startup time ranges overlapped. Values are for the vector stage, not whole Core or application PSS.

Применение: git am 0001-core-reserve-compact-history-fingerprints.patch
База: 5c110430ce62b1e57dc700294289ca44b0a2aef9
Коммит: f233895441c4112035d289f48ffa16214e32c78a
Дерево: 76c7656dca948da3377f4cf2b1d8080362e270b4
Компонент комплекта: core
