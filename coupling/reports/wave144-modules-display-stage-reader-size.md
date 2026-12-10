# Keep small completed display stages small

Modules `da2899f32b4f15811c509d261d78d6f4717ea643`, pinned Core `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Checked Dot `a5ba423d127fce4d1b944da614b84cca0db34ace`; #0377 concerns cursor reuse, not reader allocation.

A successful private display stage already knows its exact byte length. Its snapshot used to keep a default BufReader even when the *whole* file was shorter than the buffer. For completed files under 8 KiB, size the reader to the staged bytes, minimum one (a zero-capacity BufReader could report EOF without reading). For 8 KiB and above keep the original default constructor. No change to the staging writer, its flush/failure behavior, record or page budgets, discard rules, snapshot lifetime, or the canonical journal. This does not speed up a scan through a large history.

Measured in a direct Rust native fixture with real temporary files. Additional live requested heap across 32 simultaneous completed readers; this is a controlled cache-size case, **not** application PSS or a claim that 32 short snapshots usually remain alive:

| Staged contents per reader | Baseline | Patched |
|---|---:|---:|
| Empty | 262,144 B | 32 B |
| Valid 421-byte TurnSettled record with output | 262,144 B | 13,472 B |
| 4,096 bytes | 262,144 B | 131,072 B |
| 8,191 bytes | 262,144 B | 262,112 B |
| 8,192 or 12,000 bytes | 262,144 B | 262,144 B |

Plain targeted native tests: 4/4 before, 5/5 after. Metered: 6/6 before, 7/7 after. The patch adds a normal native unit test. Real writer open/finish, flush, buffers, stage reader, next and page methods compiled directly, including the existing writer-size test. 225 page sequences/operations across empty, small and larger files, forward/backward/zero limits and bad cursors, compared with a fresh default-constructed reader. Compared exact results/errors for eight actual file truncation lengths (including exactly zero) and six malformed inputs; injected failed flush preserved None. Verified empty EOF, then subsequent reading of a test-only append to the file, ensuring it was not a spurious permanent EOF. For the typed read probe, the pinned journal record, IDs and settlement payload were compiled with only the TurnSettled enum variant used; input bytes staged via the real writer's Write impl, not full product fold. serde, serde_json, memchr, uuid, anyhow and tempfile matched the Modules lockfile. Rust 1.95.0 rustfmt and forward/reverse git apply checks passed. No full Cargo/IPC/backend/GUI run, no filesystem cache or RSS measurement.
