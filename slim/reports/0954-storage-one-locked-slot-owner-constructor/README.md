# ARCH195 / #0954 — one owner for acquired slot locks

## Change

The two private kernel-lock constructors repeated the same ownership initialization: adopt the locked file and record the current process ID. Use one constructor for both modes. The normal writer still always requests an exclusive kernel lock; the existing-inode route still forwards its original `exclusive` flag. The same kernel functions are called, and the same file and PID enter the unchanged drop guard only after success. **+8/−17 product lines.**

The read route still locks an existing inode without creating or rewriting its lock file; the filesystem observations and stale-inode checks have not moved or disappeared. The writer still opens/configures its original file and updates diagnostic PID only after obtaining the lock. Refusal classification, original errors, permissions, close/unlock and on-disk formats remain unchanged.

## Source proof

- Latest Modules `458f6676df60cb37ca96cb73087d5f68fe77c7db`: `dcdbeba2ec3362cc1d4a130d8a35e7b8c01bf634 → e35e7adc3084bbb5cf29d6c2aa4a6c9f4d83a0a2 → dcdbeba2ec3362cc1d4a130d8a35e7b8c01bf634`.
- Historical Modules `f5ac48a1ead6cc7e316a0a8af64f5d9044b41860` with 86 exact Storage patches through #0948 at Dot `ad410f1220ad31d918e389c0051131dab04fe18b`: `37f291840ffb27b6f2b689ffc022774258a32179 → f45dbf0ab7fe6c9130d5ab237e1adfcafd6ef2ea → 37f291840ffb27b6f2b689ffc022774258a32179`. Apply historical context alternatives recorded in the evidence manifest, excluding optional #0824. Full reverse restores stock.
- A **single** `current.patch` serves both: SHA256 `33fdf7ff971cc1d5498dbb42afbd25907d38a84f17144bdbfe2b8e46f7dc7db9`. Reapplication fails without mutation; separately hashed physical trees match the exact Git indexes.

## Test scope

Current Modules with its full original `--offline --locked` workspace cannot check out Core dependency `83040d80a2ed41ba2eca5ea80f5acbc2e08fc9d5`. No fallback Core, stale RecordStore or downloads. Standalone RecordStore has no Core dependency. Its byte-identical crate source uses the same verified local registry versions from both outer locks; the isolated lock was pruned from those locks and verified with `cargo metadata --offline --locked --all-features`. Direct rustc links the same warm workspace feature-superset registry artifacts, including linked allocator-api2 checked against both outer locks. No full integration, packaged worker/Portable, GUI/HTTP, speed or RAM claim.

**28/28 existing tests** from the exact whole RecordStore source (7 each across latest/historical before/after), plus four exact no-feature metadata builds. A separate fresh process executable includes that side's exact, unmodified-by-the-harness `lease.rs` via `#[path]`. This isolated witness uses actual ordinary kernel locks without a packaging or Core/SDK layer. Eight matched trials ran **136 subprocesses**, with **48 successful holds/releases** and **88 expected refusals**. Tested outcomes include two concurrent readers, denial to an exclusive contender until the last reader closes, writer acquisition afterwards, existing exclusive exclusion, absent-lock non-creation, and the unchanged lock inode/diagnostic PID under the existing-only route. Dynamic PIDs and fixture paths are checked against their original owners, not discarded before assertions. No races or abnormal path modifications were introduced.

For storage headroom, both owned exact archive materializations (this result and ARCH194's baseline) were temporarily placed on checked scratch paths, then restored to their original locations. The existing symlinks worked throughout. Both moves were verified by hash before releasing any copy; final transfer proof SHA256 `1f6aaaad6f4dc4ee56da48ba5d8bd88508a19fbb0126f659d1e6052c479e5127`.
