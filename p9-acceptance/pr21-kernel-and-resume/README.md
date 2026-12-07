# P9: independent kernel witness, and why resume compatibility remains

There are two distinct trees, not a release or an assertion that the old architecture has already been removed.

- Experimental Core tree `9989b11fda8fa8e14eb35fa0f5c88756af50f479` exposes a separate `proteus-kernel` library. Its declared normal local path-dependency closure (including optional local edges) comprises only the kernel and its kernel contracts, with no Core application, conversation, UI, SDK or process adapter. Cargo metadata was compared with the ordinary staged Core family, where the experiment's standalone crate is not present. Build/dev and external dependencies are not counted by this graph. Both offline candidate check and `cargo test --offline --locked --jobs 1 -p proteus-kernel --lib` succeeded: **12/12**, including cancel-before-admission, acceptance receipt, pinned original binding and child isolation. This is a standalone crate witness, not a live switch or global integration proof.
- Real local Core CLI SHA-256 `d67a8c96234f7a3e2e3fb80a8f7137bcaecb1df9c695c4559243a2ca3b17b084` (exact composed Core `c80e7a31665448ef77307c746929a233d0cf151d`): both authenticated `POST /resume` and `POST /resume/stream` opened independent ordinary JSONL sessions, one real ordinary continuation added two messages, cold reopen preserved UUID and history and the journal prefix. Stream returned history then terminal. Unauthorized opening rejected for both. This is not a migrated-storage/default-cutover smoke.

Keep `/resume`: pinned Desktop [regular startup](https://github.com/Proteus-harness/Proteus-desktop/blob/85bfbe765abe8c43f08b4ad76935e7a767fe5012/src/ui/workspace/startup.rs#L274-L318) calls it directly; the [stream client](https://github.com/Proteus-harness/Proteus-desktop/blob/85bfbe765abe8c43f08b4ad76935e7a767fe5012/src/api/mod.rs#L153-L186) falls back to it on unsupported streaming. Current upstream [Core dispatcher](https://github.com/Proteus-harness/Proteus-core/blob/5e41a387e676c2bdc5b0b2e457bc8c4e504ae33b/crates/proteus-core/src/app_server/http.rs#L438-L450) implements both. Remove at PR21 only after migrating and measuring actual clients, not just the server test.

```sh
python3 -IB verify-resume-parity.py json CORE_SOURCE CORE_CLI REFERENCE_MODULE STORAGE_MODULE
python3 -IB verify-resume-parity.py stream CORE_SOURCE CORE_CLI REFERENCE_MODULE STORAGE_MODULE
```

No Desktop window, Portable, release, or bridge removal.
