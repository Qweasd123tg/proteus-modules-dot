# B80 Core: borrow the catalog path through canonical session-key lookup

Base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. A stored catalog summary already owns its path. The live merge cloned it for the by-value key function, which cloned it again to pass to the public by-value canonicalizer immediately borrowing it. This gives two transient PathBuf copies per stored catalog row when the live roster is nonempty. Borrow for the exact existing canonicalization and use a borrowed original fallback only for that HashMap lookup; the old owned key entry still returns the original owner on canonicalization error and the public caller's PathBuf signature remains unchanged. Existing symlink/ancestor canonicalization, fallback, workspace filtering, matched-live behavior, stable row ordering and errors are unchanged. No identity is guessed, and no canonicalization/storage validation is skipped.

./run.sh compiles the before/after route and key helpers, the actual physical canonicalizer and paths comparison, and uses actual temp files/directories and symlinks. Two tests pass, 9 physical path shapes (alias, normalized missing ancestor, empty, non-directory, NUL), 27 paired full catalog outcomes/bytes/order/trace with durable reads and clocks stubbed. Covers duplicate durable paths, live-only/current/not-in-workspace rows, missing catalog or read failures. No served HTTP, full Core/Portable, actual stored data or network.

For 4,096 existing/alias row lookups: 24,576→16,384 allocations and 1,302,528→856,064 gross B (exact two original-path copies per row); local temporary peak 262→152 B. Mixed real paths: −7,282 requests and −456,018 gross B; empty paths don't allocate. Actual filesystem-resolution timing quartiles overlap across 21 interleaved pairs; no speed, process peak memory or PSS claim.

./coapply.sh verifies strict exact standalone, B79/B80 both orders and the B80 projected queue. No publication from this lane.

Применение: git am 0001-core-borrow-catalog-session-key.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: 9e585bd17b8c5f9fb7436419437e6e7946410b7d
Дерево: 72a9d2435e92ee00f944b9d12df9cd98b1415970
