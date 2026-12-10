# Observe only the selected session journal's WAL

Modules `88752e1cf65040e5c4753a39fc2e8d2ee151ebba`; Contracts pin from its lock `7d39b05719c2f8dffc6ca2de9e1e2aa4a6aaed41`. Reviewed Dot `89a34337a44df515e308613774a8a062eb0f3d64`. Apply **one** variant: standalone, or alternate after #0677 (both result in identical four source files).

## Product change

JSONL does not use a write-ahead log, but reading a session descriptor and stamping the history source both checked for `journal.jsonl-wal`. A stray newer file (even an empty file for descriptor recency) made an older chat sort first. A changing nonempty file also invalidated an otherwise current catalog fingerprint. Normal reads paid for these metadata lookups even when no such file existed.

The backend now declares whether it owns a WAL. Both readers observe only the actual SQLite sidecar, using the native directory path. Empty/missing SQLite WALs still count the same, while a nonempty WAL is still observed. In the stamp reader the journal path buffer also serves the descriptor and WAL basenames. No files are removed or modified by the changed read paths. Journal bytes/format, writer leases, scope/incarnation checks, mixed-format rejection, and validation of actual source files and blobs are unchanged.

The durable source stamp is still an array of three optional stamps. Ordinary existing JSONL stamps match directly; a stamp that recorded an actual stray nonempty file will miss once, then no longer depend on it. A deliberate correction on Unix: a real SQLite WAL below a non-UTF-8 ancestor is now stamped instead of observing a different directory whose literal name contains the Unicode replacement character. This is a filesystem-level correction, not a claim that the JSON locator protocol supports arbitrary non-UTF-8 paths.

## Verification

Four native Rust 1.95.0 --test arms (stock, standalone, prior #0677, prior #0677 + this variant). **6/7 → 7/7** in both comparisons. The one new permanent regression fails stock because the empty unrelated sidecar changes the JSONL descriptor timestamp by 10 seconds; it passes after. Targeted binary uses the pinned source of `sessions::open`, `sessions::candidates`, source-stamp fields/functions, directory traversal and sort, workspace/path/identity/control/locator code and the exact Core DTO definitions. Third-party dependency versions checked against Modules Cargo.lock. Only temporary directories and inert contents.

* Actual candidates enumeration of two JSONL session descriptors: an unrelated sidecar on the older session was given the newest timestamp. Stock returned **[older, newer]**, patched **[newer, older]**. Wrong-backend and malformed session metadata still fail. Edits to the genuine JSONL journal or session.json still change the source stamp.
* Metadata calls counted at the affected functions' std::fs::metadata sites, **3 → 2** per JSONL source stamp, **3 → 2** per JSONL descriptor open. Counts exclude work in unchanged helper functions; no claim about all syscalls or filesystem latency.
* A real rusqlite connection in WAL mode with auto-checkpoint disabled: a committed INSERT changed the SQLite stamp before the writer closed. Separate empty/absent/nonempty sidecars exercised recency and three-slot stamp compatibility, and two adjacent Unix directory names exercised the precise SQLite WAL path.

Forward/reverse git apply checks and rustfmt verified. No full storage workspace, RPC, live profiles, GUI, application RAM or end-to-end latency measurement.
