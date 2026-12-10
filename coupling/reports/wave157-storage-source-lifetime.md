# W157: release cache source snapshots before hashing the value

Modules da2899f32b4f15811c509d261d78d6f4717ea643; Core Cargo.lock 7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41. Checked Dot 2dbf849802ab69283ca4fd8f2cf868ee6682f422. #0669 affects the locator ledger and #0694 a separate session-list index. This patch changes lifetime of the two owned snapshots in the disposable value-cache reader.

The disk snapshot and optional request snapshot have no use after their exact prefix comparison. Drop them with the raw envelope before hashing the value and resolving the session locator a second time. No change to allocation count, data format, checksum, lease, or final retirement fence.

Rust 1.95.0 native isolated exact read_cache, Core wire structs/hash, real locator/ledger/slot lease, synthetic files. 8/8 both arms; 10/10 both with controlled ledger change during hashing, including concurrent retirement; 11/11 per arm on #0588 + #0656 + #0669. Covered 192 locator outcomes, 21 cache tag/prefix variants and on-disk file integrity. Clean forward/reverse apply, rustfmt. No full Cargo, application or PSS test.

With a normal 36-byte UUID and a 4 KiB test value the hashing phase held 268 B less live Rust heap with no source argument, or 536 B less with a source argument. For an unchanged empty ledger, whole-call peak (10,060 B), allocator calls (64) and cumulative requested bytes (12,774) did **not** change. The peak is earlier during decode.

Separate interleaving: while holding the fixture slot lease the test atomically installed a 663,652-byte, 4,096-receipt ledger between the two real checks. With a provided 36-byte UUID the whole-call peak fell 1,438,746 to 1,438,210 B. With 64 KiB opaque IDs the incremental peak fell 1,504,246 to 1,372,710 B; with 256 KiB from 1,700,854 to 1,176,102 B. Oversized IDs are stress fixtures, not normal generated handles. Allocator deltas are relative to entry with prepared input; compare each pair, not across input lengths. No claim of end-to-end speed or process-memory improvement.
