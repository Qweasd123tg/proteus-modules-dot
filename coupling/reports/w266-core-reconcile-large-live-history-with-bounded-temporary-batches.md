# Core: avoid retaining a third full history at stored turn settlement

Core `1f2dd17e279212ecd23acd61732758c390b496b8`; Dot `6b71ccc66f101da325d76c71a6325bfba26a3d49`. SHA-256 `055e8fb3845c181f5cf6eec18c0b9ff0d24cc7fd006c087bd1824290bd78e176`. No prerequisites. Apply in Core. No earlier coupling/ready patch in the inventory touches runtime/history.rs.

**Real path.** Stored successful turns go from `runtime/turn.rs::run_opened_turn` (turn settlement) through `commit_history_update` to `refresh_committed_history`; recovery also uses that reconciliation. The live history and durable rows are already in memory. The old implementation always built and kept a third, fully redacted history to compare them, even if the journal agrees exactly. This is not a Desktop startup or idle baseline patch.

**Change.** For aligned unique IDs and a tail with no old IDs, compare the exact existing journal redaction in batches of up to 16 rows. Remember only changed positions. Install replacements and the new tail only after **all** rows validated; matching entries retain their live data and allocator owners. Duplicate/reordered IDs, truncation and collisions with old IDs retain the original general last-live-row merge. The unique-ID set is freed before reading the batches. The number of rows is bounded per batch; bytes are not bounded independently of the largest row. Public API, journal format, redaction implementation and security checks are unchanged. Adds a regression test: an unserializable row in a later batch must not apply an earlier replacement.

**Peak additional live requested Rust heap**, relative to the instant after constructing the live and durable inputs. In-process allocator instrumented on Linux. Not total memory, RSS or PSS.

| Synthetic history (aligned, same content) | Ordinary serde_json, before → after | preserve_order, before → after |
| --- | ---: | ---: |
| 500 rows, 256-byte text prefix | 592,698 → 21,257 B | 498,698 → 17,424 B |
| 5,000 rows, 2 KiB text prefix | 14,824,242 → 139,280 B | 13,884,242 → 139,280 B |
| 50,000 rows, 96-byte text prefix | 50,151,594 → 1,114,128 B | 40,751,594 → 1,114,128 B |

Text also contains its row number. A separate ID set, pending replacements, per-row serde work and both supplied inputs remain. The reorder/duplicate fallback still builds a complete redacted history. No claim of steady-state memory or speed improvement. Suggested field check: on the same resident chat, sample Core private-anonymous memory and whole-tree PSS across the end of a real stored turn, not just first GUI paint.

**A/B verification.** Native Rust 1.95.0, offline, exact reconciliation functions, actual production row-by-row journal redaction/serde path, production CanonicalMessage/parts layout with inert unused domain payloads and deterministic UUID generation. Every mode passed 12 targeted tests and 320 comparison cases (140 equal errors left the original state intact): duplicate last-live semantics, reordered/truncated/extended history, changed first/last/multiple rows, non-UTF-8 late serialization error, and the preserved buffer owners on the common path. No real storage process, full workspace, GUI, model, permission or OS-specific PSS test. Rustfmt/whitespace, clean-index forward and reverse patch checks passed.
