# P7 / PR16: process retirement versus cooperative reuse

Native integration tests of exact Core tree `56ef5cb60e92dbdf99ec3f132e2fb2126d5833e1`, including the previous draft-selection test and unhealthy-peer production patch. Three focused tests passed. Fixtures used explicitly pinned native reference tool and JSONL storage worker plus the CLI built by the same Cargo invocation; no external model, real project workspace or GUI. Initial run without the mandatory storage-worker binding stopped before assertions and is not counted.

- User cancellation and a deadline both leave the unfinished child unusable and verify the old process is gone.
- Pending approval/input followed by cooperative cancellation and settlement continues in the same PID.
- A nonsettling or partially written connection fails closed; this case independently checks resumability and a bounded return, not process reaping.

Build: `cargo test --offline --locked --jobs 1 -p proteus-core --test process_agent_control --no-run`. Run the three full test names in the log with `--exact`, explicitly setting `PROTEUS_TEST_BINARY`, `PROTEUS_TEST_REFERENCE_MODULE`, and `PROTEUS_TEST_SESSION_STORAGE_MODULE` to the pinned binaries. Logs and identities are in this folder. No new production code in this packet.
