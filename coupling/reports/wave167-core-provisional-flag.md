# Core: query history readiness without taking ownership of the transcript

Pinned Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`; deduplicated against Dot `dc5b14788c3ed328b6628b8a91009b1128e490a6`. Same diff applies directly or after #0730 and #0749, tested in that order. This is distinct from #0730's post-wait progress copy and #0749's replacement/destruction timing.

Three ordinary read paths (history, context map, and latest context usage) only need the provisional flag for their initial gate. They previously cloned the completed transcript Arc and immediately dropped it after reading the flag. The session publisher now returns the boolean directly while holding the existing view lock. Readiness and error-as-not-provisional semantics are identical at the same point of observation. Callers that genuinely require ownership, notably asynchronous refresh, keep their existing Arc-returning method.

**Impact:** one temporary Arc increment/decrement pair avoided per successful gate. The previous Arc clone did not itself duplicate rows or allocate transcript bytes, nor did it survive across the subsequent await. No claim about PSS or application latency.

**Checks:** compiled and exercised the entire pinned `read_transcript`, `context_map_snapshot`, and `context_usage_snapshot` entry methods, publisher getters, and progress snapshot routines in a small local Rust executable. Real response DTOs, inert storage/telemetry/refresh dependencies. One parameterized test passed on the base and again on #0730+#0749. **180 scenarios per stack** across three reads; compared serialized responses/errors, optional usage, wait and storage-read counts. Archived/resident/provisional/failed views, subsequent refresh success/failure, and absent/working/failing store covered. A read-only Arc observer at each predicate saw **2 → 1 strong owners** in the isolated successful fixtures, with no predicate invocation on stored errors. Forward/reverse patch checks, `git diff --check` and Rust 1.95.0 formatting passed. No full Core, live HTTP/GUI or model run.

Prepared stand:

`python3 w167-core/verify-flags.py core w167-core/ready.patch w162-core/ready.patch w166-core/ready.patch w145-core/candidate.jsonl rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc`
