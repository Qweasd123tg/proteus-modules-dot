# P4: independently observe the mixed server's read-only boundary

Native E74 Core tree `02938cb5e958a2c07107ac89dc15c84547cf81e7` and the unchanged E66 worker. These are test drivers, not product behavior changes. The helper sees actual model `stream` requests on the local reference-model subprocess pipe (not tool `invoke`), extracts only the exact synthetic User canaries, and forwards bytes unchanged.

**4/4 native synthetic cases**, JSONL and SQLite in both opening orders: one real model request and an appended pair in the ordinary sibling; zero observed model requests from rejected migrated-chat sends. The watched donor/Control/receiver files showed zero changes during those sends and final canonical selected history matched the fixture. All four Core processes shut down without signals. Helpers 5/5. Results omit transient process IDs.

No Desktop, default startup, real user data, concurrent installer, or selected writes on this listener. See the preceding E74 packet for sources/build receipts. This driver's `mixed.py` requires the coordinated synthetic stand inputs (prior fixture builders and exact archives), not standalone product packaging.
