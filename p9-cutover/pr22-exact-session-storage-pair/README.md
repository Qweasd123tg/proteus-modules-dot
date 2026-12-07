# P9 / PR22 — exact locked storage worker paired with the patched Core

This is a headless source-version pairing check, not a release artifact.
The older previous witness used a different worker export; here the
Modules and its Core SDK dependency use the original release-pinned Git
commits and byte-identical locked inputs.

| Component | Verified input |
| --- | --- |
| Modules | `83d532b72a8c0fbfa5af44930242f2a7ec94e7ec`, tree `21f710ac889a3a7726a09c52c209ded4afc563bf` |
| Modules' locked Core SDK | `63f8571997f0b1525826fe1223a58b457f1d8218`, tree `1737daf63ce6df2608af3eb02492a3a8a1358edf` |
| Patched Core libtest | Tree `180f195eaf64ebf603a74774411f311f6e2fa391`, [existing native receipt](https://github.com/Qweasd123tg/proteus-modules-dot/blob/1136840c837cf3a56f5b38e1bf69d26edeb339f0/p5-extensions/pr12-skip-unsubscribed-settlement/native.json) |

Original Git commit objects and all tree and blob IDs were verified in
self-contained shallow copies. The original Cargo.lock remained unchanged,
the SDK dependency retained its original URL and rev, and cached crates
were matched to the lock checksums. The worker was built with Rust 1.95.0:
`cargo build --offline --locked --jobs 1 -p proteus-session-storage-module --bin proteus-session-storage-module`
in the dev profile with debuginfo and incremental compilation disabled.

Use the worker as `PROTEUS_TEST_SESSION_STORAGE_MODULE` and the recorded
reference fixture as `PROTEUS_TEST_REFERENCE_MODULE`, then run the Core libtest
filter `app_server::http::tests::session_reads`, one test thread. Inputs were
synthetic local chats. This is the actual stock process worker, not a mock
substitute. It is still not a binary from a finished Portable, nor a proof of
a graphics path, live provider, or full release acceptance.
